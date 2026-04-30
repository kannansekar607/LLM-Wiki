import json
import random
import shutil
from datetime import datetime
from pathlib import Path

random.seed(42)

base_dir = Path(__file__).resolve().parents[1] / "data" / "wiki"
regions = ["North America", "LATAM", "EMEA", "APAC"]

client_dirs = {}
for region_dir in base_dir.iterdir():
    if not region_dir.is_dir():
        continue
    for client_dir in region_dir.iterdir():
        if not client_dir.is_dir():
            continue
        client_dirs.setdefault(client_dir.name, []).append(client_dir)

special_files = {"index.md", "log.md", "schema.md"}
client_dirs = {k: v for k, v in client_dirs.items() if k not in special_files}

for client, dirs in client_dirs.items():
    meetings = []
    created_at_values = []
    for client_dir in dirs:
        metadata_path = client_dir / "metadata.json"
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata.get("created_at"):
                created_at_values.append(metadata["created_at"])
        meeting_dir = client_dir / "meetings"
        summary_dir = client_dir / "summaries"
        if meeting_dir.exists():
            for meeting_file in meeting_dir.glob("*.json"):
                data = json.loads(meeting_file.read_text(encoding="utf-8"))
                summary_file = summary_dir / f"{meeting_file.stem}.md"
                summary_text = (
                    summary_file.read_text(encoding="utf-8") if summary_file.exists() else ""
                )
                meetings.append((meeting_file.stem, data, summary_text))

    roll = random.random()
    if roll < 0.7:
        target_count = 1
    elif roll < 0.95:
        target_count = 2
    else:
        target_count = 3
    target_regions = random.sample(regions, target_count)

    for client_dir in dirs:
        shutil.rmtree(client_dir, ignore_errors=True)

    if not meetings:
        continue
    random.shuffle(meetings)
    chunk_size = max(1, len(meetings) // target_count)
    chunks = []
    start = 0
    for idx in range(target_count):
        end = start + chunk_size
        if idx == target_count - 1:
            end = len(meetings)
        chunks.append(meetings[start:end])
        start = end

    for region, chunk in zip(target_regions, chunks):
        client_dir = base_dir / region / client
        (client_dir / "meetings").mkdir(parents=True, exist_ok=True)
        (client_dir / "summaries").mkdir(parents=True, exist_ok=True)
        created_at = created_at_values[0] if created_at_values else datetime.utcnow().isoformat()
        metadata = {"name": client, "region": region, "created_at": created_at}
        (client_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )

        for meeting_id, data, summary_text in chunk:
            data["region"] = region
            meeting_path = client_dir / "meetings" / f"{meeting_id}.json"
            meeting_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            summary_path = client_dir / "summaries" / f"{meeting_id}.md"
            if "**Region**:" in summary_text:
                lines = []
                for line in summary_text.splitlines():
                    if line.startswith("**Region**:"):
                        lines.append(f"**Region**: {region}")
                    else:
                        lines.append(line)
                summary_text = "\n".join(lines)
            summary_path.write_text(summary_text, encoding="utf-8")

print("Wiki reshaped with region-specific client distribution.")
