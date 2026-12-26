"""Operate a local swarm. Keep all branches, worktrees and logs for review."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


def state(root):
    # Only a primary checkout can own sessions. Never interpret registry as shell code.
    gitdir = root / ".git"
    if gitdir.is_symlink() or not gitdir.is_dir():
        raise ValueError("请指定主仓库根目录")
    return gitdir / "huashu-swarm.json"


def load(root):
    record = json.loads(state(root).read_text(encoding="utf8"))
    if (not re.fullmatch(r"swarm-[a-f0-9]{16}", record["session"])
            or record["root"] != str(root) or not 1 <= record["count"] <= 32):
        raise ValueError("蜂群记录与项目不符")
    return record


def trees(record):
    for number in range(1, record["count"] + 1):
        branch = f'{record["session"]}-{number}'
        yield number, Path(f'{record["root"]}-{branch}'), branch


def setup(root):
    state(root)
    files = {
        "AGENT_PROMPT.md": (HERE.parent / "references/agent-prompt-template.md").read_text(encoding="utf8"),
        "TASKS.md": "# 任务清单\n\n- [ ] Agent-1  请填写具体任务、允许修改的文件和验收命令\n",
    }
    for name, content in files.items():
        try:
            with (root / name).open("x", encoding="utf8") as f:
                f.write(content)
        except FileExistsError:
            print("保留已有文件", name)
    print("请编辑并自行提交这两个文件，再启动。")


def start(root, count):
    registry = state(root)
    if not 1 <= count <= 32 or not all(shutil.which(x) for x in ["bash", "git", "tmux", "claude"]):
        raise ValueError("需要 bash、git、tmux、claude，数量为 1 到 32")
    if run("git", "status", "--porcelain", "--untracked-files=all", cwd=root):
        raise ValueError("工作区有改动，未启动")
    for name in ("AGENT_PROMPT.md", "TASKS.md"):
        run("git", "ls-files", "--error-unmatch", "--", name, cwd=root)
        if (root / name).is_symlink() or not (root / name).is_file():
            raise ValueError(name)
    base = run("git", "symbolic-ref", "--short", "HEAD", cwd=root)
    head = run("git", "rev-parse", "--verify", "HEAD", cwd=root)
    session = "swarm-" + secrets.token_hex(8)
    record = dict(root=str(root), session=session, count=count, base=base)
    # Exclusive creation avoids accidentally replacing a live or interrupted run.
    with registry.open("x", encoding="utf8") as f:
        json.dump(record, f)
    logdir = root / ".git" / session
    logdir.mkdir(mode=0o700)
    print("保留当前运行记录", registry, session, flush=True)
    for _, path, branch in trees(record):
        if os.path.lexists(path):
            raise FileExistsError(path)
        run("git", "worktree", "add", "-b", branch, str(path), head, cwd=root)
    for number, path, _ in trees(record):
        command = shlex.join(["bash", str(HERE / "agent_loop.sh"), str(number), str(path), str(logdir),
                              os.getenv("MAX_SESSIONS", "1"), os.getenv("MODEL", "")])
        if number == 1:
            run("tmux", "new-session", "-d", "-s", session, "-x", "200", "-y", "50", command)
        else:
            run("tmux", "split-window", "-t", "=" + session, command)
            run("tmux", "select-layout", "-t", "=" + session, "tiled")
    print("观察进度  tmux attach -t", session)


def panes(record):
    result = subprocess.run(["tmux", "list-panes", "-t", "=" + record["session"], "-F", "#{pane_id}"],
                            text=True, capture_output=True)
    if result.returncode and not any(x in result.stderr.lower() for x in
                                     ("no server running", "can't find session", "no such file or directory")):
        raise RuntimeError(result.stderr.strip())
    return result.stdout.splitlines()


def inspect_trees(root, record):
    problems = []
    for _, path, branch in trees(record):
        try:
            if path.is_symlink() or not (path / ".git").is_file():
                raise ValueError("工作树丢失或已替换")
            common = Path(run("git", "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=path))
            if common.resolve() != (root / ".git").resolve() or run("git", "branch", "--show-current", cwd=path) != branch:
                raise ValueError("工作树归属或分支不符")
            if run("git", "status", "--porcelain", "--untracked-files=all", cwd=path):
                raise ValueError("有改动或冲突")
            run("git", "merge-base", "--is-ancestor", "HEAD", "refs/heads/" + record["base"], cwd=path)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            problems.append(f"{path} 未合并或无法核验，已保留 ({exc})")
        else:
            print("已合并，保留", path)
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "start", "stop", "status", "send"])
    parser.add_argument("root", type=Path)
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.action == "setup":
        return setup(root)
    if args.action == "start":
        return start(root, int(args.value or "1"))
    record = load(root)
    if args.action == "send":
        if not args.value:
            parser.error("缺少指令")
        folder = root / ".git" / record["session"]
        if folder.is_symlink():
            raise ValueError("无效的日志目录")
        temp = folder / secrets.token_hex(16)
        with temp.open("x", encoding="utf8") as f:
            f.write(args.value)
        temp.replace(folder / "HUMAN_INPUT.md")
        print("已写入，下一轮生效")
        return
    running = panes(record)
    print(record["session"], "活动窗格", len(running))
    if args.action == "stop" and running:
        run("tmux", "kill-session", "-t", "=" + record["session"])
    problems = inspect_trees(root, record)
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"未完成，保留工作现场。{exc}")
