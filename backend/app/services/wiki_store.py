from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..models import ClientSummary, MeetingRecord, MeetingSummary

logger = logging.getLogger("wiki_store")


def _utcnow() -> datetime:
    """Timezone-aware UTC now. Replaces the deprecated datetime.utcnow()."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class WikiStore:
    def __init__(self, base_path: Path) -> None:
        self.base_path = base_path
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.index_path = self.base_path / "index.md"
        self.log_path = self.base_path / "log.md"

        # In-memory cache for `_load_all_meetings`. Invalidated by directory
        # mtime + file count, so adding/removing a record forces a refresh
        # but back-to-back reads (e.g. a dashboard that calls `/metrics`,
        # `/clients`, and `/wiki/tree` on each render) reuse the cache.
        self._records_cache: Optional[List[MeetingRecord]] = None
        self._records_signature: Optional[Tuple[float, int]] = None
        self._cache_lock = threading.RLock()

    @staticmethod
    def _record_dirs(record_type: str) -> Tuple[str, str]:
        if record_type == "market_insight":
            return "insights", "insight_summaries"
        return "meetings", "summaries"

    def list_clients(self) -> List[ClientSummary]:
        clients: List[ClientSummary] = []
        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            for client_dir in region_dir.iterdir():
                if not client_dir.is_dir():
                    continue
                metadata = self._read_json(client_dir / "metadata.json")
                if metadata:
                    meetings_dir = client_dir / "meetings"
                    insights_dir = client_dir / "insights"
                    meetings_count = (
                        (len(list(meetings_dir.glob("*.json"))) if meetings_dir.exists() else 0)
                        + (len(list(insights_dir.glob("*.json"))) if insights_dir.exists() else 0)
                    )
                    clients.append(
                        ClientSummary(
                            name=metadata.get("name", client_dir.name),
                            region=metadata.get("region", region_dir.name),
                            meetings_count=meetings_count,
                        )
                    )
        return sorted(clients, key=lambda item: (item.region, item.name))

    def ensure_client(self, region: str, client_name: str) -> Path:
        client_dir = self.base_path / region / client_name
        client_dir.mkdir(parents=True, exist_ok=True)
        (client_dir / "meetings").mkdir(exist_ok=True)
        (client_dir / "summaries").mkdir(exist_ok=True)
        (client_dir / "insights").mkdir(exist_ok=True)
        (client_dir / "insight_summaries").mkdir(exist_ok=True)

        metadata_path = client_dir / "metadata.json"
        if not metadata_path.exists():
            metadata = {
                "name": client_name,
                "region": region,
                "created_at": _utcnow().isoformat(),
            }
            metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        else:
            metadata = self._read_json(metadata_path)
            if metadata and metadata.get("region") != region:
                metadata["region"] = region
                metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return client_dir

    def save_meeting(
        self, meeting: MeetingRecord, summary_text: str | None = None
    ) -> Tuple[str, Path]:
        meeting_id = meeting.meeting_id or str(uuid.uuid4())
        client_dir = self.ensure_client(meeting.region, meeting.client_name)
        record_type = getattr(meeting, "record_type", "client_meeting") or "client_meeting"
        record_folder, summary_folder = self._record_dirs(record_type)
        meeting_path = client_dir / record_folder / f"{meeting_id}.json"
        summary_path = client_dir / summary_folder / f"{meeting_id}.md"

        record = {
            "meeting_id": meeting_id,
            "client_name": meeting.client_name,
            "region": meeting.region,
            "timestamp": meeting.timestamp.isoformat(),
            "answers": meeting.answers,
            "record_type": record_type,
        }
        meeting_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        summary_path.write_text(summary_text or "Summary unavailable.", encoding="utf-8")
        action = "ingest-insight" if record_type == "market_insight" else "ingest"
        self._append_log(action, meeting.client_name, meeting_id)
        self._invalidate_cache()
        # `index.md` is purely a human-readable artifact; rebuilding it
        # required a full re-scan of the wiki on every save which was
        # expensive on Windows/OneDrive. Append the new entry incrementally
        # and let admins call `/api/wiki/rebuild` when they want a clean
        # regeneration.
        self._append_index_entry(meeting.client_name, meeting.region, meeting_id, record_type)
        return meeting_id, summary_path

    def get_client_region(self, client_name: str) -> str | None:
        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            client_dir = region_dir / client_name
            if not client_dir.exists():
                continue
            metadata = self._read_json(client_dir / "metadata.json")
            return metadata.get("region", region_dir.name) if metadata else region_dir.name
        return None

    def build_context(
        self, client_name: str | None = None, region: str | None = None, limit: int = 6
    ) -> Tuple[str, List[str]]:
        walk_start = time.perf_counter()
        summaries: List[Tuple[datetime, Path]] = []
        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            if region and region_dir.name != region:
                continue
            for client_dir in region_dir.iterdir():
                if not client_dir.is_dir():
                    continue
                if client_name and client_dir.name != client_name:
                    continue
                for sub in ("summaries", "insight_summaries"):
                    summary_dir = client_dir / sub
                    if not summary_dir.exists():
                        continue
                    for summary_file in summary_dir.glob("*.md"):
                        timestamp = datetime.fromtimestamp(summary_file.stat().st_mtime)
                        summaries.append((timestamp, summary_file))
        walk_ms = (time.perf_counter() - walk_start) * 1000

        summaries.sort(key=lambda item: item[0], reverse=True)
        selected = summaries[:limit]
        read_start = time.perf_counter()
        context_chunks = []
        sources = []
        total_chars = 0
        for _, path in selected:
            try:
                rel = path.relative_to(self.base_path)
            except ValueError:
                rel = path
            display_path = str(rel).replace("\\", "/")
            try:
                content = path.read_text(encoding="utf-8")
            except OSError as exc:
                logger.warning("[store] build_context: failed to read %s: %s", path, exc)
                continue
            context_chunks.append(f"Source: {display_path}\n{content}")
            sources.append(display_path)
            total_chars += len(content)
        read_ms = (time.perf_counter() - read_start) * 1000
        logger.info(
            "[store] build_context: scanned=%d selected=%d chars=%d "
            "walk=%.1fms read=%.1fms (client=%s region=%s)",
            len(summaries),
            len(selected),
            total_chars,
            walk_ms,
            read_ms,
            client_name,
            region,
        )
        return "\n\n---\n\n".join(context_chunks), sources

    def get_metrics(self) -> Dict[str, object]:
        records = self._load_all_meetings()
        meetings = [r for r in records if r.record_type == "client_meeting"]
        meetings_by_region = Counter([meeting.region for meeting in meetings])
        opportunities_count = sum(
            1
            for record in records
            if record.answers.get("opportunities", "").strip()
            or record.answers.get("opportunity_implications", "").strip()
        )
        challenges_count = sum(
            1 for meeting in meetings if meeting.answers.get("challenges", "").strip()
        )
        competitor_mentions = sum(
            1
            for record in records
            if record.answers.get("competitor_news", "").strip()
            or record.answers.get("competitive_landscape", "").strip()
        )

        recent_activity = sorted(records, key=lambda item: item.timestamp, reverse=True)[:8]
        recent_activity_payload = [
            MeetingSummary(
                meeting_id=record.meeting_id,
                client_name=record.client_name,
                region=record.region,
                timestamp=record.timestamp,
                highlights=(
                    record.answers.get("meeting_objective")
                    or record.answers.get("topic_area")
                    or ""
                )[:140],
            )
            for record in recent_activity
        ]

        return {
            "total_clients": len({(r.region, r.client_name) for r in records}),
            "total_meetings": len(meetings),
            "meetings_by_region": dict(meetings_by_region),
            "opportunities_count": opportunities_count,
            "challenges_count": challenges_count,
            "competitor_mentions": competitor_mentions,
            "recent_activity": recent_activity_payload,
        }

    def record_query(self, question: str, client_name: str | None = None) -> None:
        target = client_name or "all-clients"
        self._append_log("query", target, question[:80])

    # ── Wiki browsing helpers ────────────────────────────────────────────────
    def get_wiki_tree(self) -> List[Dict[str, object]]:
        """Return the wiki structure as a list of regions, each containing
        clients with counts of meetings and market insights."""
        records = self._load_all_meetings()

        tree: Dict[str, Dict[str, Dict[str, int]]] = {}
        for record in records:
            region_bucket = tree.setdefault(record.region, {})
            client_bucket = region_bucket.setdefault(
                record.client_name,
                {"meetings": 0, "insights": 0, "latest_ts": ""},
            )
            if record.record_type == "market_insight":
                client_bucket["insights"] += 1
            else:
                client_bucket["meetings"] += 1
            ts_iso = record.timestamp.isoformat()
            if ts_iso > str(client_bucket["latest_ts"]):
                client_bucket["latest_ts"] = ts_iso

        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            for client_dir in region_dir.iterdir():
                if not client_dir.is_dir():
                    continue
                metadata = self._read_json(client_dir / "metadata.json")
                if not metadata:
                    continue
                region = metadata.get("region", region_dir.name)
                name = metadata.get("name", client_dir.name)
                region_bucket = tree.setdefault(region, {})
                if name not in region_bucket:
                    region_bucket[name] = {
                        "meetings": 0,
                        "insights": 0,
                        "latest_ts": "",
                    }

        result: List[Dict[str, object]] = []
        for region in sorted(tree.keys()):
            clients_payload = []
            for client_name in sorted(tree[region].keys()):
                stats = tree[region][client_name]
                clients_payload.append(
                    {
                        "name": client_name,
                        "region": region,
                        "meetings_count": int(stats["meetings"]),
                        "insights_count": int(stats["insights"]),
                        "total_records": int(stats["meetings"]) + int(stats["insights"]),
                        "latest_timestamp": stats["latest_ts"] or None,
                    }
                )
            total_meetings = sum(c["meetings_count"] for c in clients_payload)
            total_insights = sum(c["insights_count"] for c in clients_payload)
            result.append(
                {
                    "region": region,
                    "clients_count": len(clients_payload),
                    "meetings_count": total_meetings,
                    "insights_count": total_insights,
                    "clients": clients_payload,
                }
            )
        return result

    def get_wiki_overview(self) -> Dict[str, object]:
        records = self._load_all_meetings()
        meetings = [r for r in records if r.record_type != "market_insight"]
        insights = [r for r in records if r.record_type == "market_insight"]
        regions = {r.region for r in records}
        clients = {(r.region, r.client_name) for r in records}
        return {
            "total_regions": len(regions),
            "total_clients": len(clients),
            "total_meetings": len(meetings),
            "total_insights": len(insights),
            "total_records": len(records),
        }

    def list_records(
        self,
        region: str | None = None,
        client_name: str | None = None,
        record_type: str | None = None,
    ) -> List[Dict[str, object]]:
        items: List[Dict[str, object]] = []
        for record in self._load_all_meetings():
            if region and record.region != region:
                continue
            if client_name and record.client_name != client_name:
                continue
            if record_type and record.record_type != record_type:
                continue

            answers = record.answers or {}
            headline = (
                answers.get("meeting_objective")
                or answers.get("topic_area")
                or answers.get("key_trends")
                or answers.get("market_insights")
                or ""
            )
            items.append(
                {
                    "meeting_id": record.meeting_id,
                    "client_name": record.client_name,
                    "region": record.region,
                    "timestamp": record.timestamp.isoformat(),
                    "record_type": record.record_type,
                    "headline": headline[:180],
                }
            )

        items.sort(key=lambda item: item["timestamp"], reverse=True)
        return items

    def get_record_detail(
        self, region: str, client_name: str, record_type: str, record_id: str
    ) -> Dict[str, object] | None:
        record_folder, summary_folder = self._record_dirs(record_type)
        client_dir = self.base_path / region / client_name
        record_path = client_dir / record_folder / f"{record_id}.json"
        summary_path = client_dir / summary_folder / f"{record_id}.md"
        if not record_path.exists():
            return None
        record = self._read_json(record_path)
        if not record:
            return None
        summary = (
            summary_path.read_text(encoding="utf-8") if summary_path.exists() else ""
        )
        return {
            "meeting_id": record.get("meeting_id", record_id),
            "client_name": record.get("client_name", client_name),
            "region": record.get("region", region),
            "timestamp": record.get("timestamp"),
            "record_type": record.get(
                "record_type",
                "market_insight" if record_type == "market_insight" else "client_meeting",
            ),
            "answers": record.get("answers", {}),
            "summary_markdown": summary,
        }

    def rebuild_index_and_log(self) -> None:
        records = sorted(
            self._load_all_meetings(),
            key=lambda item: item.timestamp,
            reverse=True,
        )
        log_lines = []
        for record in records:
            timestamp = record.timestamp.strftime("%Y-%m-%d")
            action = (
                "ingest-insight" if record.record_type == "market_insight" else "ingest"
            )
            log_lines.append(
                f"## [{timestamp}] {action} | {record.client_name} | {record.meeting_id}"
            )
        if log_lines:
            self.log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
        else:
            self.log_path.write_text("", encoding="utf-8")

        self._rebuild_index()

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        ts = datetime.fromisoformat(value)
        if ts.tzinfo is not None:
            ts = ts.astimezone(tz=None).replace(tzinfo=None)
        return ts

    def _wiki_signature(self) -> Tuple[float, int]:
        """Cheap signature representing the wiki's current state.

        We hash on (max mtime of any record json, total record count).
        Adding/removing a record changes the count; editing one changes
        the mtime. This is good enough for a small filesystem-backed wiki.
        """
        max_mtime = 0.0
        count = 0
        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            for client_dir in region_dir.iterdir():
                if not client_dir.is_dir():
                    continue
                for sub in ("meetings", "insights"):
                    target = client_dir / sub
                    if not target.exists():
                        continue
                    for record_file in target.glob("*.json"):
                        try:
                            stat = record_file.stat()
                        except OSError:
                            continue
                        if stat.st_mtime > max_mtime:
                            max_mtime = stat.st_mtime
                        count += 1
        return max_mtime, count

    def _invalidate_cache(self) -> None:
        with self._cache_lock:
            self._records_cache = None
            self._records_signature = None

    def _load_all_meetings(self) -> List[MeetingRecord]:
        sig_start = time.perf_counter()
        signature = self._wiki_signature()
        sig_ms = (time.perf_counter() - sig_start) * 1000
        with self._cache_lock:
            if (
                self._records_cache is not None
                and self._records_signature == signature
            ):
                if sig_ms > 50:
                    logger.info(
                        "[store] meetings cache hit (n=%d) but signature walk took %.1fms",
                        len(self._records_cache),
                        sig_ms,
                    )
                return self._records_cache

        load_start = time.perf_counter()
        meetings: List[MeetingRecord] = []
        skipped = 0
        for region_dir in self.base_path.iterdir():
            if not region_dir.is_dir():
                continue
            for client_dir in region_dir.iterdir():
                if not client_dir.is_dir():
                    continue
                for sub_name, default_type in (
                    ("meetings", "client_meeting"),
                    ("insights", "market_insight"),
                ):
                    meeting_dir = client_dir / sub_name
                    if not meeting_dir.exists():
                        continue
                    for meeting_file in meeting_dir.glob("*.json"):
                        data = self._read_json(meeting_file)
                        if not data:
                            skipped += 1
                            continue
                        try:
                            timestamp = self._parse_timestamp(data["timestamp"])
                        except (KeyError, ValueError):
                            skipped += 1
                            continue
                        meetings.append(
                            MeetingRecord(
                                meeting_id=data.get("meeting_id", meeting_file.stem),
                                client_name=data.get("client_name", client_dir.name),
                                region=data.get("region", region_dir.name),
                                timestamp=timestamp,
                                answers=data.get("answers", {}),
                                record_type=data.get("record_type", default_type),
                            )
                        )
        load_ms = (time.perf_counter() - load_start) * 1000

        with self._cache_lock:
            self._records_cache = meetings
            self._records_signature = signature
        logger.info(
            "[store] meetings cache miss: loaded=%d skipped=%d signature=%.1fms load=%.1fms",
            len(meetings),
            skipped,
            sig_ms,
            load_ms,
        )
        return meetings

    @staticmethod
    def _read_json(path: Path) -> Dict:
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _append_log(self, action: str, client: str, entry: str) -> None:
        timestamp = _utcnow().strftime("%Y-%m-%d")
        line = f"## [{timestamp}] {action} | {client} | {entry}\n"
        # Append-mode write — previously the entire log file was read and
        # rewritten on every action, which was O(N) per call and grew the
        # cost of every save linearly with history.
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(line)

    def _append_index_entry(
        self, client_name: str, region: str, record_id: str, record_type: str
    ) -> None:
        """Cheap incremental update for index.md.

        The full `_rebuild_index` requires re-scanning the entire wiki, which
        we do on demand via `/api/wiki/rebuild`. For everyday saves we just
        append a one-line entry; the file may drift from a freshly-rebuilt
        version but stays useful and is bounded by O(1) per save.
        """
        if record_type == "market_insight":
            sub = "insight_summaries"
            label = "insight"
        else:
            sub = "summaries"
            label = "summary"
        line = (
            f"- {_utcnow().date().isoformat()} | {client_name} ({region}) | "
            f"[{label}]({region}/{client_name}/{sub}/{record_id}.md)\n"
        )
        # Lazy initialisation: if the file doesn't exist, seed it with a header.
        if not self.index_path.exists():
            self.index_path.write_text(
                "# Wiki Index\n\n## Latest Records\n\n", encoding="utf-8"
            )
        with self.index_path.open("a", encoding="utf-8") as handle:
            handle.write(line)

    def _rebuild_index(self) -> None:
        records = sorted(
            self._load_all_meetings(),
            key=lambda item: item.timestamp,
            reverse=True,
        )
        regions: Dict[str, set] = {}
        for record in records:
            regions.setdefault(record.region, set()).add(record.client_name)

        lines = ["# Wiki Index", "", "## Clients by Region", ""]
        for region, clients in sorted(regions.items()):
            lines.append(f"### {region}")
            for client in sorted(clients):
                lines.append(f"- {client}")
            lines.append("")

        meetings = [r for r in records if r.record_type == "client_meeting"]
        insights = [r for r in records if r.record_type == "market_insight"]

        lines.append("## Latest Meetings")
        lines.append("")
        for meeting in meetings[:50]:
            summary_path = (
                f"{meeting.region}/{meeting.client_name}/summaries/{meeting.meeting_id}.md"
            )
            lines.append(
                f"- {meeting.timestamp.date()} | {meeting.client_name} | "
                f"[summary]({summary_path})"
            )

        if insights:
            lines.append("")
            lines.append("## Latest Market Insights")
            lines.append("")
            for insight in insights[:50]:
                summary_path = (
                    f"{insight.region}/{insight.client_name}/insight_summaries/{insight.meeting_id}.md"
                )
                lines.append(
                    f"- {insight.timestamp.date()} | {insight.client_name} | "
                    f"[insight]({summary_path})"
                )
        self.index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
