---
name: skill-lifecycle
description: >-
  Use at the start of any task, or when the user asks "what skills do I have",
  "is there a skill for this", or repeats a similar job again. Manages installed
  agent skills across all AI tools: inventories them, recommends which to use,
  tracks real usage, fills gaps from the marketplace, audits and backs up.
  Always shows its selection process and candidates; with several matches it
  lets the user pick a combination. Read-only and offline unless asked to search.
description_zh: >-
  任务开始时、用户问"我有哪些技能"、或同类工作再次出现时使用。管理本机所有 AI 工具里
  已装的技能：清点清单、按任务推荐、记录真实调用、缺的从市场补、体检归档、备份迁移。
  推荐时一定先展示筛选过程和候选；单个对口说明默认直接开工，多个候选给出带优点的
  组合让用户选。默认只读本地、不联网，只有用户要求找新技能时才联网。
license: MIT
version: 0.3.0
author: dawn-cell
---

# 技能管家 (Skill Lifecycle)

**顾问 + 流程编排 + 管家，三位一体。**

- **管家**：清点、去重、体检、更新检查、归档、启用/禁用、备份迁移
- **顾问**：按当前任务推荐本地已有的，缺的去市场找
- **流程编排**：把几个技能串成一条能跑通的工作流

> 第三位叫「流程编排」不叫「项目管理」，因为它只管**技能怎么串**，不管任务、负责人、截止日期和进度。那些是另一个产品的事。

解决的问题：**装了一大堆 skill，不知道每个干什么，也不知道该用哪个。**

**两条硬约束**：全平台可用（不依赖任何单一平台专有工具）；面向各行各业普通工作者（不是给程序员定制的）。

---

## 五条原则

| 原则 | 具体要求 |
|---|---|
| **先展示，再选择** | 每次推荐都亮出过程和候选。**1 个明确对口** → 亮推荐卡，说明按它开工（可叫停换）；**多个候选 / 要串流程** → 停下来给 2-3 套带优点的组合，等用户回编号再动 |
| **过程必须真实** | 卡里的数字（扫描数、命中数、筛掉谁）只能来自脚本实际输出，没跑就不写，绝不编造步骤 |
| **要装新的，必须问** | 未经同意绝不执行安装命令 |
| **只读本地，不联网** | 清单不出本机；只有用户要"找新技能"才联网 |
| **省着读上下文** | 一次最多精读 3 个技能的 SKILL.md 全文 |
| **没有数据就说没有** | `used_source: none` 时写"未知"，绝不把 0 次说成"没用过" |

---

## 脚本速查

> `scripts/` 指本技能目录下的脚本。Windows 用 `python`，macOS / Linux 用 `python3`。

| 想干什么 | 命令 |
|---|---|
| 扫一遍家底 | `discover.py` |
| 按需求找技能 | `search.py "写测试用例"` |
| **去市场找**（本地没有时） | `market.py "做 PPT" --verify` |
| 体检报告 | `report.py` |
| **汇总真实使用** | `collect.py` |
| 别再推 / 停用 / 归档 | `manage.py snooze\|disable\|archive <名字>` |
| 拆业务流程 | `workflow.py <类型>` |
| 备份 / 恢复 | `backup.py export` / `import <zip>` |
| 查更新 | `update.py` |

---

## 触发时机

- 用户下达任何**任务型**请求
- 用户问"我有哪些技能""装了什么""有没有工具能做这个"
- 用户抱怨"每次都要从头讲一遍"
- 用户想清理："哪些没用过""把重复的去掉"

**不触发**：纯闲聊、纯知识问答、用户明确说"别用技能"。

---

## 核心判断（每次任务都走一遍）

```
用户提需求
   │
   ├─ 1. 清单存在吗？
   │     不存在 → discover.py（几十毫秒，直接扫）→ 记下扫描数
   │
   ├─ 2. 本地有对口技能？（search.py → 复核描述）
   │     ├─ 恰好 1 个明确对口 → 亮推荐卡，按它开工
   │     │      （同时告诉用户：回「换」或「不用」可以叫停）
   │     └─ 多个候选 / 要串整条流程 ↓
   │
   ├─ 3. 多个候选？
   │     是 → 给 2-3 套组合，每套一句优点 + 代价，等用户回编号
   │     否 ↓
   │
   ├─ 4. 市场有达标的？
   │     有 → 「市场有 xxx（1.2 万安装，MIT），装吗？」  【问一次，等回答】
   │     没有 ↓
   │
   └─ 5. 都没有 → 一句话说明没有达标的，然后从零直接做
```

**推荐卡怎么出**：详细模板见 `references/advise.md`。卡片必须包含「过程（扫描/检索/复核的真实数字）+ 候选（名字、来源、覆盖什么）+ 建议（单个默认或组合选项）」。

**判断完别忘了**：用户问"哪些在用"时，先跑 `collect.py` 把 hook 日志汇总进清单。
没有 hook 日志就直说"没有真实使用数据"，不要拿 0 次当"没用过"。

---

## 什么时候读哪个细则

按需读，不要一次全读进上下文：

| 遇到什么情况 | 读这个 |
|---|---|
| 要出体检报告、判断"该删哪个"、做备份 | `references/audit.md` |
| 要推荐技能、决定怎么说话、判断要不要沉淀 | `references/advise.md` |
| 要拆业务流程、给多套方案 | `references/workflow.md` |
| 要配真实使用数据采集、解读使用统计 | `references/collect.md` |

**没遇到就別读。** 主文件的判断流程够应付 80% 的情况。

---

## 平台差异

| 平台 | 技能目录 |
|---|---|
| Claude Code | `~/.claude/skills/` |
| CodeBuddy / WorkBuddy | `~/.codebuddy/skills/`、`~/.workbuddy/skills/` |
| DSH | `~/.dsh/skills/` |
| Cursor | `~/.cursor/skills/` |
| Codex | `~/.codex/skills/` |
| Gemini CLI | `~/.gemini/skills/` |
| Windsurf | `~/.codeium/windsurf/skills/` |
| Cline | `~/.cline/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| **共享目录** | `~/.agents/skills/`（多工具共用，优先放这里） |

新建技能优先放 `~/.agents/skills/`，一份能覆盖好几个工具。

---

## 数据存哪

```
~/.skill-lifecycle/
├── state.json     技能清单 + 记账 + 状态位
├── index.json     检索索引（自动重建，不用管）
└── usage.log      真实调用日志（需配 hook，见 references/collect.md）
```

用户目录，**不在技能目录里** —— 更新技能不会冲掉记录，也不会被 git 追踪。
换位置设环境变量 `SKILL_LIFECYCLE_HOME`。

---

## 隐私

- 只读技能目录里的 `SKILL.md`，**不读代码、文档、对话内容**
- 使用日志只记：时间、技能名、会话 ID、工作目录
- 清单和日志都在本地，**不上传**
- 卸载 = 删技能目录 + 删 `~/.skill-lifecycle/`

---

## 常见问题

**Q: 扫描慢吗？**
A: 47 个技能实测 37 毫秒，每次直接扫，不搞缓存。

**Q: 每次都会跳出来说话吗？**
A: 会亮一张推荐卡（过程 + 候选），这是设计如此；单个明确匹配时不额外等确认，多个候选时才停下让你选。没匹配时只说一句"没有达标的"就开做。

**Q: 没装 Node 怎么办？**
A: 扫描、检索、推荐、备份照常，只有"下载新技能"和"远端更新检查"用不了。

**Q: 为什么 `used` 全是 0？**
A: 没配采集 hook。见 `references/collect.md`。配好之前，0 不代表"没用过"，代表"没数据"。

**Q: 检索搜不到怎么办？**
A: BM25 只认字面。换个说法再搜；还不行就是本地真没有。别硬凑。
