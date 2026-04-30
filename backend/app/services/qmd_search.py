from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class QmdResult:
    docid: str
    path: str
    score: float
    snippet: str
    content: str


class QmdSearch:
    """Thin wrapper around the qmd Node CLI.

    Note: this is no longer used on the hot wiki-query path. Wiki queries are
    served by the in-process `WikiSearch` (BM25). qmd remains available for
    admin/maintenance endpoints (`/api/wiki/reindex`, `/api/wiki/search/status`)
    in case the operator wants to keep the external qmd index in sync, but
    every external call now has:

    - a subprocess timeout (so a hung qmd never hangs the request),
    - a thread-safe one-time `ensure_index` (was running on every query),
    - direct file reads instead of `qmd get` for each result.
    """

    DEFAULT_TIMEOUT = 30.0

    def __init__(self, wiki_root: Path, cache_root: Path) -> None:
        self.wiki_root = wiki_root
        self.cache_root = cache_root
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.qmd_cmd = self._resolve_qmd_cmd()
        self.logger = logging.getLogger("qmd")
        self._index_ready = False
        self._index_lock = threading.Lock()

    def _resolve_qmd_cmd(self) -> List[str]:
        package_dir = (
            Path(__file__).resolve().parents[3]
            / "frontend"
            / "node_modules"
            / "@tobilu"
            / "qmd"
        )
        cli_path = package_dir / "dist" / "cli" / "qmd.js"
        return ["node", str(cli_path)]

    def _env(self) -> dict:
        env = os.environ.copy()
        env["XDG_CACHE_HOME"] = str(self.cache_root)
        return env

    def _run(
        self,
        args: List[str],
        check: bool = True,
        timeout: Optional[float] = None,
    ) -> subprocess.CompletedProcess:
        self.logger.info("qmd exec: %s", " ".join(args))
        try:
            result = subprocess.run(
                args,
                check=check,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=self._env(),
                timeout=timeout if timeout is not None else self.DEFAULT_TIMEOUT,
            )
        except subprocess.TimeoutExpired as exc:
            self.logger.warning("qmd timed out after %ss: %s", exc.timeout, exc.cmd)
            raise RuntimeError(
                f"qmd command timed out after {exc.timeout} seconds"
            ) from exc
        if result.stdout.strip():
            self.logger.info("qmd stdout: %s", result.stdout.strip())
        if result.stderr.strip():
            self.logger.warning("qmd stderr: %s", result.stderr.strip())
        return result

    def ensure_index(self, force: bool = False) -> None:
        """Make sure the qmd collection exists. Runs at most once per process
        unless `force=True` is passed (used by the explicit reindex endpoint).
        """
        if self._index_ready and not force:
            return
        with self._index_lock:
            if self._index_ready and not force:
                return
            self.logger.info("Ensuring qmd index for wiki path: %s", self.wiki_root)
            collection_path = str(self.wiki_root)
            self._run(
                [
                    *self.qmd_cmd,
                    "collection",
                    "add",
                    collection_path,
                    "--name",
                    "wiki",
                    "--mask",
                    "**/*.md",
                ],
                check=False,
            )
            self._run(
                [
                    *self.qmd_cmd,
                    "context",
                    "add",
                    "qmd://wiki",
                    "Sales meeting summaries and client insights",
                ],
                check=False,
            )
            self._index_ready = True

    def reindex(self) -> None:
        self.logger.info("Reindexing qmd store...")
        self.ensure_index(force=True)
        # `update` and `embed` can be slow on large corpora; allow a longer
        # window than for normal queries.
        self._run([*self.qmd_cmd, "update"], timeout=300.0)
        self._run([*self.qmd_cmd, "embed"], timeout=600.0)
        self.logger.info("qmd reindex complete.")

    def status(self) -> str:
        self.logger.info("Fetching qmd status.")
        try:
            result = self._run([*self.qmd_cmd, "status"], check=False)
        except RuntimeError as exc:
            return str(exc)
        return result.stdout.strip() or result.stderr.strip()

    def query(
        self,
        query: str,
        collection: str = "wiki",
        limit: int = 6,
        min_score: float = 0.25,
        timeout: float = 90.0,
    ) -> List[QmdResult]:
        """Run a qmd query. Kept for completeness; not used by the wiki-query
        hot path anymore. Note: this can still take tens of seconds because
        qmd performs LLM-based query expansion and reranking server-side.
        """
        self.ensure_index()
        self.logger.info("qmd query: '%s'", query)
        try:
            result = self._run(
                [
                    *self.qmd_cmd,
                    "query",
                    "--json",
                    "-n",
                    str(limit),
                    "--min-score",
                    str(min_score),
                    "--collection",
                    collection,
                    query,
                ],
                timeout=timeout,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("qmd CLI not found") from exc

        payload = result.stdout.strip()
        if not payload:
            return []

        try:
            raw_results = json.loads(payload)
        except json.JSONDecodeError:
            self.logger.warning("qmd json parse failed.")
            return []

        results: List[QmdResult] = []
        for item in raw_results[:limit]:
            docid = item.get("docid") or item.get("id") or ""
            path = item.get("path") or item.get("file") or item.get("displayPath") or ""
            snippet = item.get("snippet") or ""
            score = float(item.get("score", 0))
            content = self._read_local(path)
            results.append(
                QmdResult(
                    docid=docid,
                    path=path,
                    score=score,
                    snippet=snippet,
                    content=content,
                )
            )
        return results

    def _read_local(self, qmd_path: str) -> str:
        """Resolve a qmd:// path back to a local file and read it.

        This replaces the previous `qmd get` subprocess per result, which
        spawned a Node process for each hit (~1.5s startup × N).
        """
        if not qmd_path:
            return ""
        rel: Optional[str] = None
        if qmd_path.startswith("qmd://wiki/"):
            rel = qmd_path[len("qmd://wiki/") :]
        elif qmd_path.startswith("qmd://"):
            after = qmd_path[len("qmd://") :]
            _, _, rel = after.partition("/")
        else:
            rel = qmd_path

        if not rel:
            return ""

        # qmd lowercases path segments; try the raw form first then a
        # case-insensitive walk fallback.
        candidate = (self.wiki_root / rel).resolve()
        try:
            return candidate.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass

        # Case-insensitive lookup: walk segment by segment.
        current = self.wiki_root
        for segment in Path(rel).parts:
            try:
                entries = {p.name.lower(): p for p in current.iterdir()}
            except OSError:
                return ""
            match = entries.get(segment.lower())
            if match is None:
                return ""
            current = match
        try:
            return current.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
