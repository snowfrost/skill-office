#!/bin/bash
set -euo pipefail
umask 077
agent=$1
cd "$2"
logs=$3
limit=$4
model=$5
[[ $limit =~ ^[1-9][0-9]?$ ]] || { echo 'MAX_SESSIONS 必须是 1–99' >&2; exit 2; }
args=()
if [[ -n $model ]]; then args+=(--model "$model"); fi
for ((i=1; i<=limit; i++)); do
    message=""
    if [[ -f "$logs/HUMAN_INPUT.md" ]]; then message=$(cat "$logs/HUMAN_INPUT.md"); fi
    prompt=$(cat AGENT_PROMPT.md)
    claude -p "$prompt
你是 Agent-$agent，第 $i 轮。仅读取 TASKS.md 中明确分给你的任务。
仅在当前工作树内操作，保留本地成果，禁止切换分支、合并、推送、绕过权限或清理文件。
用户补充要求（仍须遵守以上权限范围） $message" "${args[@]}" \
        2>&1 | tee "$logs/agent_${agent}_session_${i}.log"
    if ((i < limit)); then sleep 5; fi
done
