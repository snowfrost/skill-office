"""Search one explicitly selected CSV. Return physical line spans."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import sys


def search(path, owner, keywords, columns=("作者", "日期", "内容")):
    if not owner.strip() or any(not word.strip() for word in keywords) or len(set(columns)) != 3:
        raise ValueError("作者、关键词不可为空，三列须不同")
    author, day, text = columns
    matches = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        names = rows.fieldnames or []
        if any(names.count(name) != 1 for name in columns):
            raise ValueError("需各有一列 " + "、".join(columns))
        while True:
            first = rows.line_num + 1
            row = next(rows, None)
            if row is None:
                break
            if None in row or not all((row.get(name) or "").strip() for name in columns):
                raise ValueError(f"第 {rows.line_num} 行缺字段或有多余列")
            try:
                if date.fromisoformat(row[day]).isoformat() != row[day]:
                    raise ValueError()
            except ValueError:
                raise ValueError(f"第 {rows.line_num} 行日期需为 YYYY-MM-DD") from None
            if row[author].strip() == owner.strip() and any(w.casefold() in row[text].casefold() for w in keywords):
                matches.append(dict(file=str(path), lines=[first, rows.line_num], owner=owner,
                                    date=row[day], content=row[text]))
    return matches


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--keyword", required=True, action="append")
    parser.add_argument("--owner-column", default="作者")
    parser.add_argument("--date-column", default="日期")
    parser.add_argument("--text-column", default="内容")
    args = parser.parse_args()
    try:
        data = search(args.file, args.owner, args.keyword, (args.owner_column, args.date_column, args.text_column))
    except (OSError, ValueError, csv.Error) as exc:
        print("未接入个人素材库或数据无效", exc, file=sys.stderr)
        return 2
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
