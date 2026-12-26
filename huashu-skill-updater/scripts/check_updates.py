"""Inventory copied and Git installations. Never write dates on a failed check."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

META = ".huashu-skill-meta.json"
SHA = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?")
REPO = re.compile(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9._-]*")


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).stdout.strip()


def git_source(path):
    url = run(["git", "-C", str(path), "remote", "get-url", "origin"])
    repo = re.sub(r"^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)", "", url)
    repo = repo.rstrip("/").removesuffix(".git")
    local = run(["git", "-C", str(path), "rev-parse", "HEAD"])
    if repo == url or not REPO.fullmatch(repo) or not SHA.fullmatch(local):
        raise ValueError("来源或提交格式不符")
    return repo, local


def remote_head(repo):
    output = run(["git", "ls-remote", f"https://github.com/{repo}.git", "HEAD"])
    return output.split()[0] if output else ""


def write_atomic(path, content):
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    Path(tmp.name).replace(path)


def inspect(path, mark_checked=False, offline=False):
    meta_file = path / META
    if path.is_symlink() or meta_file.is_symlink():
        return "unknown", "跳过链接目录或元数据链接"
    if (path / ".git").exists():
        repo, local = git_source(path)
        if not path.name.startswith("huashu-") and not repo.startswith("alchaincyf/"):
            return None
        meta = None
    elif meta_file.is_file():
        meta = json.loads(meta_file.read_text(encoding="utf8"))
        if not isinstance(meta, dict) or meta.get("name", path.name) != path.name:
            raise ValueError("清单与目录不符")
        repo, local = meta.get("repo"), meta.get("commit")
        if not REPO.fullmatch(str(repo)) or not SHA.fullmatch(str(local)):
            raise ValueError("来源或安装版本未识别")
    elif path.name.startswith("huashu-"):
        return "unknown", "未识别来源或版本"
    else:
        return None
    if offline:
        return "local", f"{repo} @ {local[:10]} 未联网"
    remote = remote_head(repo)
    if not remote or not SHA.fullmatch(remote):
        return "unknown", "无法核实远程提交"
    if mark_checked:
        today = datetime.date.today().isoformat()
        if meta is not None:
            meta["last_checked"] = today
            write_atomic(meta_file, json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
        else:
            write_atomic(path / ".last-update-check", today + "\n")
    if local == remote:
        return "ok", f"{repo} 来源版本一致 {local[:10]}"
    return "different", f"{repo} 待比较 {local[:10]} 与 {remote[:10]}"


def inventory(root, mark_checked=False, offline=False):
    for path in sorted(root.iterdir()):
        if not (path / "SKILL.md").is_file():
            continue
        if not (path.name.startswith("huashu-") or (path / META).exists() or (path / ".git").exists()):
            continue
        try:
            result = inspect(path, mark_checked, offline)
        except (OSError, ValueError, subprocess.SubprocessError):
            result = ("unknown", "无法核实来源或版本，检查元数据和访问权限")
        if result:
            yield path.name, *result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, required=True)
    parser.add_argument("--mark-checked", action="store_true")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if not args.skills_dir.is_dir() or (args.offline and args.mark_checked):
        parser.error("确认目录，离线模式不能写检查日期")
    rows = list(inventory(args.skills_dir, args.mark_checked, args.offline))
    for row in rows:
        print(*row)
    print("盘点", len(rows), "项")
    statuses = {row[1] for row in rows}
    if not rows or "unknown" in statuses:
        return 2
    return int("different" in statuses)


if __name__ == "__main__":
    raise SystemExit(main())
