---
name: khazix-skills
description: "为 khazix 技能集合选择具体工作流。用户点名 khazix 或询问该集合的写作、改稿、素材处理与发布流程时使用。只导航到已安装的相关技能。"
license: MIT
metadata:
  slug: khazix-skills
  version: 1.0.0
  displayName: khazix-skills
  summary: khazix-skills专用技能集合
  category: 其他
  framework:
  - Claude Code
  - Codex
  - Hermes Agent
  - OpenClaw
  - QClaw
  - WorkBuddy
  platform: multi-platform
  homepage: https://github.com/1991513ccie-png
  repository: https://github.com/1991513ccie-png
---

# Khazix 工作流导航

这个入口负责选择本合集内的写作工作流。先根据请求识别交付物，再检查下表的相邻技能是否已安装。相对路径以本文件所在目录为基准。

| 用户需要 | 优先读取 | 交付 |
| --- | --- | --- |
| 写一篇有个人观点的长文 | [khazix-writer](../khazix-writer/SKILL.md) | 提纲、成稿与待核事实 |
| 保留原声轻改 | [huashu-article-edit](../huashu-article-edit/SKILL.md) | 修订稿与实质变化 |
| 检查过度模板化的语言 | [human-writing](../human-writing/SKILL.md) | 逐处示例和可直接替换的句子 |
| 校对错字与逻辑 | [huashu-proofreading](../huashu-proofreading/SKILL.md) | 原句、修订和理由 |
| 将文章转成 X 贴文 | [huashu-article-to-x](../huashu-article-to-x/SKILL.md) | 短贴或分条草稿 |

只加载匹配项。多目标请求按创作、修改、校对、分发顺序处理，保留原文、事实出处及用户署名。未给原文而需编辑时先索取原文。单独安装且缺少相邻技能时，说明缺少哪一项，直接按表中要求给基础交付并标明未调用该技能，不得假称已调度。仅交付草稿，发布或外传需单独授权。
