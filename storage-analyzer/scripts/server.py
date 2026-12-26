"""Compatibility entry. Generate a static report or review an explicit quarantine.
No HTTP service, permanent removal, shell commands or file-manager invocation.
"""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile


def check(path, home):
    if not path.is_absolute() or ".." in path.parts or path.resolve(strict=True) != path:
        raise ValueError(f"需要未重定向的绝对路径 {path}")
    roots = (home / "Library/Caches", home / "AppData/Local/Temp", home / ".cache")
    if not any(root in path.parents for root in roots) or path.is_dir():
        raise ValueError(f"仅允许缓存内的单个普通文件 {path}")
    for part in (path, *path.parents):
        meta = part.lstat()
        if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"拒绝链接或重解析点 {path}")
        if part == home:
            break
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("不是独立普通文件")
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


def plan(data, selected, home):
    # The report alone cannot grant authority. Require explicit, exact file names.
    if not selected or not isinstance(selected, list):
        raise ValueError("需要逐个指定文件")
    eligible = {Path(item) for group in data.get("green", []) for item in group.get("trash_paths", [])}
    blocked = {Path(item) for color in ("yellow", "red") for group in data.get(color, [])
               for item in [group.get("path"), *group.get("trash_paths", []), *group.get("app_paths", [])] if item}
    result = {}
    for path in selected:
        if path not in eligible or path in result or any(p == path or p in path.parents for p in blocked):
            raise ValueError(f"文件未核准、重复或分级冲突 {path}")
        result[path] = check(path, home)
    return result


def quarantine(batch, home):
    folder = Path(tempfile.mkdtemp(prefix="storage-review-", dir=home))
    paths = {path: folder / f"{i}-{path.name}" for i, path in enumerate(batch, 1)}
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({str(v): str(k) for k, v in paths.items()}, indent=2), encoding="utf8")
    print("保留恢复清单", manifest, flush=True)
    failed = False
    for path, dest in paths.items():
        try:
            if failed:
                print("未执行", path)
                continue
            if check(path, home) != batch[path] or os.path.lexists(dest):
                raise ValueError("文件已变化或目标已存在")
            path.rename(dest)
            print("已隔离", path, dest)
        except (ValueError, OSError) as exc:
            print("失败", path, exc)
            failed = True
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--file", type=Path, action="append")
    parser.add_argument("--quarantine", action="store_true")
    args = parser.parse_args()
    if not args.file:
        if args.quarantine:
            parser.error("未指定文件")
        from build_report import main as build
        build()
        return 0
    home = Path.home().resolve()
    batch = plan(json.loads(args.analysis.read_text(encoding="utf8")), args.file, home)
    if not args.quarantine:
        print("仅预览", *batch, sep="\n")
        return 0
    return quarantine(batch, home)


if __name__ == "__main__":
    raise SystemExit(main())
