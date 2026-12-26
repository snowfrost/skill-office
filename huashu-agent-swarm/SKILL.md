---
name: huashu-agent-swarm
description: "用户指定蜂群模式或多代理并行开发时，基于本地 Git 工作树、tmux 和任务清单分工。确认数据范围、费用和轮次后启动。"
---

# 本地多 Agent 蜂群

适合能按文件或模块拆分的并行开发。使用 Git 主工作区、Python 3.9+、Bash、tmux 和已配置的 Claude CLI。先说明代理数、模型、轮次、允许发送给模型的项目内容和费用，获得授权后才启动。以下命令从技能根目录运行。

1. 运行 `bash scripts/setup_project.sh "$project"`。只补缺失模板，不操作索引。用户确认项目目标和验收命令，在 TASKS.md 逐个写明 Agent-1、Agent-2 等各自负责的文件，审阅 AGENT_PROMPT.md 并提交这两个文件。旧模板如有自动推送或越权指令先移除。
2. 在干净项目中执行 `bash scripts/start_swarm.sh 2 "$project"`。默认 1 个代理，每个只跑 1 轮。可设置 MODEL 和 MAX_SESSIONS（1–99）。为本次运行分配独立会话和新分支，基于当前提交，无需远端。记录写在项目的 .git/huashu-swarm.json，日志在 .git/会话名/。运行失败时保留记录。
3. 用 `bash scripts/status.sh "$project"` 核对各工作树，或用 `python3 scripts/dashboard.py "$project" 8420` 在 127.0.0.1 查看只读面板，输入终端提示的一次性启动口令。任务总数来自主工作区，代理进度以日志为准。用 `bash scripts/send_input.sh "$project" "补充要求"` 更新本次运行的指令，下一轮读取，已经结束的代理不会自动重启。
4. 仅在用户要求停机时运行 `bash scripts/stop_swarm.sh "$project"`。只停止已登记的 tmux 会话，保留全部分支、工作树和日志。有冲突、改动、未合并提交或记录异常时返回非零。审阅差异、逐个测试后再按用户指示集成。
5. 再次启动前核验旧会话确已停止，并另存登记文件。中断时可用 `git worktree list` 核对已建立的分支。只在明确要求清理时，对照记录逐个复核归属、是否已合并、是否存在未跟踪或忽略文件。禁止按通配符、目录前缀或强制模式清理。

设计背景见 [协作经验](references/carlini-lessons.md)，具体执行权限以本页和用户授权为准。
