---
name: ljg-word
description: Deep-dive English word mastery tool. Deconstructs a single English word into core semantics and epiphany. Use when user asks to explain/master a specific English word.
metadata:
  version: 1.0.1
  user_invocable: true
---

## Usage

<example>
User: Deeply explain the word "Serendipity".
Assistant: [保留 Serendipity 原始写法，按下列步骤直接解释]
</example>

## Instructions

目标不是翻译，而是让用户掌握这个词的深层含义和用法。

保留输入的原始大小写、拼写和上下文，直接在对话中用 Markdown 输出。大小写或语境会改变读音和含义时，分列词形、音标、释义和常见搭配。句首大写不足以确定词义，缺少上下文时保留多个可能。

例如 `polish` /ˈpɒlɪʃ/ 可指擦亮，搭配 `polish shoes`。`Polish` /ˈpəʊlɪʃ/ 可指波兰语，搭配 `speak Polish`。上例采用英式音标。

### 输出结构

#### 1. 标题行

```
## {原始词形}  /{音标}/  {中文翻译}
```

#### 2. 核心语义

- **原始画面**: 有可靠词源依据时给出来源。无法考证的意象明确标为「记忆辅助」，不得当作词源事实。
- **核心意象**: 提炼公式（例如：温暖 + 时间 + 保护 = 孕育）。
- **解释**: 用充满洞见的语言阐述其深层含义与现代用法。分段清晰，**加粗**关键词。要有穿透力，展现词源、多领域含义之间的内在联系。

#### 3. 一语道破

一句中英双语的金句，必须具有哲学高度，总结该词的灵魂。用引用格式：

```
> "English sentence. 中文金句。"
```
