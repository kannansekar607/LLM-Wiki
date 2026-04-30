from __future__ import annotations

import logging
import math
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger("wiki_search")

# Files at the wiki root that are bookkeeping artifacts and must never be
# returned as retrieval results. They pollute answers (e.g. log.md ranks high
# on generic queries) and add tokens to the LLM prompt for no benefit.
_EXCLUDED_ROOT_FILES = {"log.md", "index.md", "schema.md"}

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")

# A small English stopword list. Kept intentionally short — the corpus is
# domain-specific, so we don't want to drop terms like "client" or "market".
_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "while", "of", "at", "by",
    "for", "with", "about", "against", "between", "into", "through", "during",
    "before", "after", "above", "below", "to", "from", "up", "down", "in",
    "out", "on", "off", "over", "under", "again", "further", "then", "once",
    "is", "am", "are", "was", "were", "be", "been", "being", "have", "has",
    "had", "do", "does", "did", "will", "would", "should", "could", "can",
    "may", "might", "must", "shall", "this", "that", "these", "those", "i",
    "you", "he", "she", "it", "we", "they", "them", "his", "her", "their",
    "what", "which", "who", "whom", "how", "why", "where", "when", "there",
    "here", "any", "all", "some", "no", "not", "only", "own", "same", "so",
    "than", "too", "very", "s", "t", "just", "as", "also",
}


def _tokenize(text: str) -> List[str]:
    return [
        token.lower()
        for token in _TOKEN_RE.findall(text or "")
        if token.lower() not in _STOPWORDS and len(token) > 1
    ]


@dataclass
class WikiDoc:
    path: Path
    rel_path: str
    region: str
    client_name: str
    record_id: str
    record_type: str
    text: str
    tokens: List[str]
    term_freq: Dict[str, int]
    length: int
    mtime: float


@dataclass
class SearchHit:
    path: str
    score: float
    snippet: str
    content: str
    region: str
    client_name: str
    record_type: str


class WikiSearch:
    """In-process BM25 search over the wiki markdown summaries.

    Replaces the previous external `qmd` CLI pipeline which spawned multiple
    Node subprocesses per query and ran an LLM-based rerank pass, taking
    ~60–100 seconds per query. For our corpus (≈130 small markdown files)
    a pure-Python BM25 returns in tens of milliseconds.

    Index freshness is maintained by checking directory + file mtimes on
    each query call; if anything changed, the affected files are re-parsed.
    """

    # BM25 hyperparameters (Okapi BM25). These work well for short docs.
    _K1 = 1.5
    _B = 0.75

    def __init__(self, wiki_root: Path) -> None:
        self.wiki_root = wiki_root
        self._docs: Dict[str, WikiDoc] = {}
        self._idf: Dict[str, float] = {}
        self._avg_len: float = 0.0
        self._lock = threading.RLock()
        self._last_scan_signature: Optional[Tuple[float, int]] = None

    # ── Public API ───────────────────────────────────────────────────────

    def query(
        self,
        question: str,
        limit: int = 6,
        client_name: Optional[str] = None,
        region: Optional[str] = None,
        min_score: float = 0.0,
    ) -> List[SearchHit]:
        total_start = time.perf_counter()

        refresh_start = time.perf_counter()
        self._refresh_if_stale()
        refresh_ms = (time.perf_counter() - refresh_start) * 1000

        terms = _tokenize(question)
        if not terms:
            logger.info(
                "[search] query=%r tokens=0 (only stopwords); returning 0 hits in %.1f ms",
                question,
                (time.perf_counter() - total_start) * 1000,
            )
            return []

        with self._lock:
            score_start = time.perf_counter()
            scored: List[Tuple[float, WikiDoc]] = []
            considered = 0
            filtered_out_client = 0
            filtered_out_region = 0
            for doc in self._docs.values():
                if client_name and doc.client_name.lower() != client_name.lower():
                    filtered_out_client += 1
                    continue
                if region and doc.region.lower() != region.lower():
                    filtered_out_region += 1
                    continue
                considered += 1
                score = self._bm25_score(terms, doc)
                if doc.client_name.lower() in question.lower():
                    score += 1.5
                if score > min_score:
                    scored.append((score, doc))

            scored.sort(key=lambda item: item[0], reverse=True)
            top = scored[:limit]
            score_ms = (time.perf_counter() - score_start) * 1000

            snippet_start = time.perf_counter()
            hits = [
                SearchHit(
                    path=doc.rel_path,
                    score=round(score, 4),
                    snippet=self._snippet(doc.text, terms),
                    content=doc.text,
                    region=doc.region,
                    client_name=doc.client_name,
                    record_type=doc.record_type,
                )
                for score, doc in top
            ]
            snippet_ms = (time.perf_counter() - snippet_start) * 1000

        total_ms = (time.perf_counter() - total_start) * 1000
        logger.info(
            "[search] query=%r tokens=%d corpus=%d considered=%d "
            "filtered(client=%d,region=%d) scored=%d returned=%d "
            "refresh=%.1fms score=%.1fms snippet=%.1fms total=%.1fms",
            question[:80],
            len(terms),
            len(self._docs),
            considered,
            filtered_out_client,
            filtered_out_region,
            len(scored),
            len(hits),
            refresh_ms,
            score_ms,
            snippet_ms,
            total_ms,
        )
        if logger.isEnabledFor(logging.DEBUG):
            for hit in hits:
                logger.debug("[search]   hit score=%.3f path=%s", hit.score, hit.path)
        return hits

    def reindex(self) -> Dict[str, int]:
        with self._lock:
            self._docs.clear()
            self._last_scan_signature = None
        self._refresh_if_stale(force=True)
        return {"documents": len(self._docs)}

    def status(self) -> Dict[str, object]:
        self._refresh_if_stale()
        with self._lock:
            return {
                "documents": len(self._docs),
                "average_length": round(self._avg_len, 2),
                "wiki_root": str(self.wiki_root),
            }

    # ── Internal helpers ─────────────────────────────────────────────────

    def _refresh_if_stale(self, force: bool = False) -> None:
        if not self.wiki_root.exists():
            with self._lock:
                self._docs.clear()
                self._idf.clear()
                self._avg_len = 0.0
            return

        walk_start = time.perf_counter()
        max_mtime = 0.0
        file_count = 0
        candidate_files: List[Path] = []
        for md_file in self.wiki_root.rglob("*.md"):
            if md_file.parent == self.wiki_root and md_file.name in _EXCLUDED_ROOT_FILES:
                continue
            try:
                stat = md_file.stat()
            except OSError:
                continue
            if stat.st_mtime > max_mtime:
                max_mtime = stat.st_mtime
            file_count += 1
            candidate_files.append(md_file)
        walk_ms = (time.perf_counter() - walk_start) * 1000

        signature = (max_mtime, file_count)
        if not force and signature == self._last_scan_signature:
            if walk_ms > 50:
                # Walk itself was slow even though nothing changed — useful
                # signal when running on OneDrive-synced folders.
                logger.info(
                    "[search] refresh: %d files scanned, no changes, walk=%.1fms",
                    file_count,
                    walk_ms,
                )
            return

        parse_start = time.perf_counter()
        reused = 0
        reparsed = 0
        failed = 0
        with self._lock:
            existing = self._docs
            new_docs: Dict[str, WikiDoc] = {}
            for md_file in candidate_files:
                key = str(md_file)
                try:
                    mtime = md_file.stat().st_mtime
                except OSError:
                    failed += 1
                    continue
                cached = existing.get(key)
                if cached is not None and cached.mtime == mtime:
                    new_docs[key] = cached
                    reused += 1
                    continue
                doc = self._build_doc(md_file, mtime)
                if doc is not None:
                    new_docs[key] = doc
                    reparsed += 1
                else:
                    failed += 1

            self._docs = new_docs
            stats_start = time.perf_counter()
            self._recompute_global_stats()
            stats_ms = (time.perf_counter() - stats_start) * 1000
            self._last_scan_signature = signature

        parse_ms = (time.perf_counter() - parse_start) * 1000
        logger.info(
            "[search] refresh: corpus=%d (reparsed=%d, reused=%d, failed=%d) "
            "walk=%.1fms parse=%.1fms stats=%.1fms",
            len(self._docs),
            reparsed,
            reused,
            failed,
            walk_ms,
            parse_ms,
            stats_ms,
        )

    def _build_doc(self, md_file: Path, mtime: float) -> Optional[WikiDoc]:
        try:
            text = md_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

        try:
            rel = md_file.relative_to(self.wiki_root)
        except ValueError:
            rel = md_file
        parts = rel.parts
        # Expected layout: <region>/<client>/<summaries|insight_summaries>/<id>.md
        region = parts[0] if len(parts) >= 1 else "Unknown"
        client_name = parts[1] if len(parts) >= 2 else md_file.stem
        sub = parts[2] if len(parts) >= 3 else ""
        record_id = md_file.stem
        record_type = "market_insight" if sub == "insight_summaries" else "client_meeting"

        # Augment the searchable text with the client name and region — this
        # makes "Aspire Mobility" / "APAC" type queries match even when the
        # markdown body doesn't repeat the name verbatim.
        searchable = f"{client_name}\n{region}\n{text}"
        tokens = _tokenize(searchable)
        if not tokens:
            return None
        term_freq: Dict[str, int] = {}
        for token in tokens:
            term_freq[token] = term_freq.get(token, 0) + 1

        return WikiDoc(
            path=md_file,
            rel_path=str(rel).replace("\\", "/"),
            region=region,
            client_name=client_name,
            record_id=record_id,
            record_type=record_type,
            text=text,
            tokens=tokens,
            term_freq=term_freq,
            length=len(tokens),
            mtime=mtime,
        )

    def _recompute_global_stats(self) -> None:
        if not self._docs:
            self._idf = {}
            self._avg_len = 0.0
            return

        total_docs = len(self._docs)
        df: Dict[str, int] = {}
        total_len = 0
        for doc in self._docs.values():
            total_len += doc.length
            for term in doc.term_freq:
                df[term] = df.get(term, 0) + 1
        self._avg_len = total_len / total_docs if total_docs else 0.0

        # Standard BM25 IDF (clipped to be non-negative for tiny corpora).
        idf: Dict[str, float] = {}
        for term, freq in df.items():
            value = math.log(1 + (total_docs - freq + 0.5) / (freq + 0.5))
            idf[term] = max(value, 0.0)
        self._idf = idf

    def _bm25_score(self, terms: Iterable[str], doc: WikiDoc) -> float:
        if doc.length == 0 or self._avg_len == 0:
            return 0.0
        score = 0.0
        length_norm = 1 - self._B + self._B * (doc.length / self._avg_len)
        for term in terms:
            tf = doc.term_freq.get(term, 0)
            if not tf:
                continue
            idf = self._idf.get(term, 0.0)
            numerator = tf * (self._K1 + 1)
            denominator = tf + self._K1 * length_norm
            score += idf * (numerator / denominator)
        return score

    @staticmethod
    def _snippet(text: str, terms: Iterable[str], window: int = 240) -> str:
        if not text:
            return ""
        lower = text.lower()
        for term in terms:
            idx = lower.find(term)
            if idx != -1:
                start = max(0, idx - window // 3)
                end = min(len(text), idx + window)
                snippet = text[start:end].strip()
                prefix = "…" if start > 0 else ""
                suffix = "…" if end < len(text) else ""
                return f"{prefix}{snippet}{suffix}".replace("\r", "").replace("\n", " ")
        return text[:window].strip().replace("\r", "").replace("\n", " ")
