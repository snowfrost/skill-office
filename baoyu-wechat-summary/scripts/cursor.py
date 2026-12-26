"""Select an incremental digest from an authorized JSON export. Never commit history here."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def timestamp(value):
    if isinstance(value, (float, int)):
        return datetime.fromtimestamp(value / 1000 if value >= 10**12 else value, timezone.utc)
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("A full timestamp including year and timezone is required")
    return parsed.astimezone(timezone.utc)


def select(messages, previous):
    boundary = timestamp(previous["last_message_time"]) if previous else None
    seen = set(map(str, previous.get("last_message_ids", [])))
    if previous and not seen:
        raise ValueError("Legacy cursor: review the overlap before starting a new history")
    selected = []
    duplicates = set()
    for message in messages:
        instant = timestamp(message["timestamp"])
        key = next((str(message[k]) for k in ("id", "msg_id", "local_id")
                    if message.get(k) not in ("", None)), None)
        if key is None:
            raise ValueError("A stable message ID is required to advance the cursor")
        if key in duplicates or (boundary and (instant < boundary or (instant == boundary and key in seen))):
            continue
        selected.append((instant, key, message))
        duplicates.add(key)
    selected.sort(key=lambda item: item[0])
    if not selected:
        return [], None
    latest = selected[-1][0]
    ids = {key for instant, key, _ in selected if instant == latest}
    if boundary == latest:
        ids.update(seen)
    return [item[2] for item in selected], {
        "last_message_time": latest.isoformat(),
        "last_message_ids": sorted(ids),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--group", required=True)
    args = parser.parse_args()
    previous = {}
    if args.history:
        history = json.loads(args.history.read_text(encoding="utf-8-sig"))
        if history["group_id"] != args.group:
            raise ValueError("History group does not match requested group")
        previous = history["last_digest"]
    selected, candidate = select(json.loads(args.source.read_text(encoding="utf-8-sig")), previous)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(selected, output, ensure_ascii=False)
    print(json.dumps(candidate))


if __name__ == "__main__":
    main()
