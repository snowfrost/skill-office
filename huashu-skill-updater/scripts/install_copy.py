"""Install one tested skill from a clean, verified local Git checkout."""
import argparse
import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid

from check_updates import META, git_source, run


def install(source, root, apply=False):
    source, root = source.resolve(strict=True), root.resolve(strict=True)
    target = root / source.name
    if not source.name.startswith("huashu-") or not (source / "SKILL.md").is_file():
        raise ValueError("需要已验证的 huashu-* 目录")
    if root == source or root in source.parents or source in root.parents:
        raise ValueError("来源与目标不得嵌套")
    if target.is_symlink() or (target / ".git").exists() or (target.exists() and not target.is_dir()):
        raise ValueError("仅允许普通复制安装目录")
    repo, commit = git_source(source)
    prefix = run(["git", "-C", str(source), "rev-parse", "--show-prefix"]).rstrip("/")
    git = ["git", "-C", str(source)]
    if run(git + ["status", "--porcelain", "--untracked-files=all", "--", "."]):
        raise ValueError("来源含未提交内容")
    paths = [Path(p) for p in run(git + ["ls-files", "-z", "--", "."]).split("\0") if p]
    if Path("SKILL.md") not in paths or any(p.is_absolute() or ".." in p.parts or
            (source / p).is_symlink() or not (source / p).is_file() for p in paths):
        raise ValueError("入口、链接或路径校验失败")
    print(repo, prefix, commit, "→", target, len(paths), "files")
    if not apply:
        return
    meta = dict(name=source.name, repo=repo, commit=commit, subdir=prefix,
                installed_at=datetime.date.today().isoformat())
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        staging = Path(tmp) / source.name
        for rel in paths:
            src, dest = source / rel, staging / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            if sha256(src.read_bytes()).digest() != sha256(dest.read_bytes()).digest():
                raise OSError("复制后校验失败")
        (staging / META).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        backup = root.parent / f"{source.name}.backup-{uuid.uuid4().hex}"
        if target.exists():
            print("保留备份", backup, flush=True)
            target.rename(backup)
        try:
            staging.rename(target)
        except OSError:
            if backup.exists() and not os.path.lexists(target):
                backup.rename(target)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--skills-dir", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    install(args.source, args.skills_dir, args.apply)
