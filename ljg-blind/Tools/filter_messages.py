"""Filter explicitly selected Codex JSONL files by message-local date."""
import argparse
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re


def filter_messages(inputs, target, include_text=False):
    stats = dict(files=0, unreadable=0, malformed=0, subagents=0, messages=0)
    result = []
    seen = set()
    for source in inputs:
        if source.is_symlink() or not source.exists():
            stats["unreadable"] += 1
            continue
        files = source.rglob("*.jsonl") if source.is_dir() else [source]
        for file in files:
            if file.is_symlink() or file.suffix.lower() != ".jsonl" or file.resolve() in seen:
                continue
            seen.add(file.resolve())
            hits = []
            try:
                with file.open(encoding="utf-8-sig") as stream:
                    stats["files"] += 1
                    for line in stream:
                        try:
                            event = json.loads(line)
                            payload = event.get("payload") or {}
                            if event.get("type") == "session_meta":
                                origin = payload.get("source")
                                if isinstance(origin, dict) and "subagent" in origin:
                                    stats["subagents"] += 1
                                    hits.clear()
                                    break
                            if event.get("type") != "response_item" or payload.get("type") != "message" or payload.get("role") != "user":
                                continue
                            stamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00")).astimezone()
                            if stamp.date() != target:
                                continue
                            text = "\n".join(part["text"] for part in payload["content"]
                                             if part.get("type") == "input_text").strip()
                            if not text or re.search(r"^(?:<recommended_plugins>|<environment_context>|<task-notification>)|ljg-blind|扫盲区", text, re.I):
                                continue
                            hits.append({"time": stamp.isoformat(), "text": text} if include_text else None)
                        except (KeyError, ValueError, TypeError, AttributeError):
                            stats["malformed"] += 1
            except (OSError, UnicodeError):
                stats["unreadable"] += 1
                continue
            stats["messages"] += len(hits)
            if include_text:
                result.extend(hits)
    return dict(date=target.isoformat(), coverage=stats, **({"messages": result} if include_text else {}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="+")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    parser.add_argument("--include-text", action="store_true")
    args = parser.parse_args()
    print(json.dumps(filter_messages(args.inputs, args.date, args.include_text), ensure_ascii=False))
