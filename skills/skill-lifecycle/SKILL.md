---
name: skill-lifecycle
description: >-
  Use at the start of any task, or when the user asks "what skills do I have",
  "is there a skill for this", or repeats a similar job again. Manages installed
  agent skills across all your AI tools: inventories them, recommends which to
  use for the current task, fills gaps from the marketplace, archives stale ones,
  and backs up the whole set. Read-only and offline unless the user asks to search.
description_zh: >-
  任务开始时、用户问"我有哪些技能"、或同类工作再次出现时使用。管理本机所有 AI 工具里
  已装的技能：清点清单、按当前任务推荐该用哪个、缺的从市场补、把吃灰的归档、整份备份。
  默认只读本地文件、不联网，只有用户要求找新技能时才联网。
license: MIT
---

# 技能管家 (Skill Lifecycle)

**顾问 + 项目管理 + 管家，三位一体。**

- **管家**：清点、去重、体检、更新检查、归档、启用/禁用、备份迁移
- **顾问**：按当前任务推荐本地已有的，缺的补网络上的
- **项目管理**：把几个技能组织成一条能跑通的工作流

解决的核心烦恼：**装了一大堆 skill，不知道每个干什么，也不知道该用哪个。**

**硬约束：全平台可用。** 不依赖任何单一平台的专有工具或格式。

---

## 四条不可违背的原则

| 原则 | 具体要求 |
|---|---|
| **本地有，就别问** | 命中本地技能时最多说一行，然后直接干。不要问"要不要用" |
| **要装新的，必须问** | 未经用户同意，绝不执行任何安装命令 |
| **只读本地，不联网** | 扫描只读文件系统；清单不出本机；只有用户要"找新技能"才联网 |
| **技能多了要省着读** | 一次最多读 3 个技能的 SKILL.md 全文。检索出 10 个也只精读前 3 个 |

---

## 脚本速查

> 下文所有 `scripts/xxx.py` 都指**本技能所在目录**下的脚本。
> Windows 用 `python`，macOS / Linux 用 `python3`。

| 想干什么 | 命令 |
|---|---|
| 扫一遍家底 | `python scripts/discover.py` |
| 按需求找技能 | `python scripts/search.py "写测试用例"` |
| 重建检索索引 | `python scripts/search.py --build` |
| 体检报告 | `python scripts/report.py` |
| 记一次使用 | `python scripts/manage.py use <名字>` |
| 别再推这个 | `python scripts/manage.py snooze <名字>` |
| 停用 / 启用 | `python scripts/manage.py disable/enable <名字>` |
| 归档 / 取消归档 | `python scripts/manage.py archive/unarchive <名字>` |
| 按状态筛选 | `python scripts/manage.py list --filter=unused` |
| 拆业务流程 | `python scripts/workflow.py <类型>` |
| 备份 / 恢复 | `python scripts/backup.py export` / `import <zip>` |
| 查更新 | `python scripts/update.py` |

---

## 触发时机

出现以下任一情况就执行本技能：

- 用户下达任何**任务型**请求
- 用户问"我有哪些技能""装了什么""有没有工具能做这个"
- 用户抱怨"每次都要从头讲一遍"
- 同类工作**第二次**出现（见沉淀章节）

**不要**在纯闲聊、纯知识问答、用户明确说"别用技能"时触发。

---

## 第零步：摸清家底

清单不存在时，先扫描：

```bash
python scripts/discover.py
```

结果写到 `~/.skill-lifecycle/state.json`（可用环境变量 `SKILL_LIFECYCLE_HOME` 改位置）。
**数据放用户目录，不放技能目录** —— 这样更新技能不会冲掉记录，也不会被 git 追踪。

扫完顺手建检索索引：

```bash
python scripts/search.py --build
```

**首次运行**说一句结论，例如：

> 你有 24 个技能，分散在 2 个工具里，其中 1 个装了两次（ppt-maker）。
> 想看去重和体检结果就说"看看我的技能"。

**之后每次**直接扫就行。扫描很快（44 个技能实测 32 毫秒），不需要缓存跳过逻辑。
技能有增减时也靠重扫发现，不要相信旧清单。

---

## 第一步：按需求找（顾问）

用户提了需求，先检索本地：

```bash
python scripts/search.py "<用户需求的关键词>"
```

BM25 检索，返回相关度最高的几个。**但相关度只反映字面重合，必须再读描述判断一次。**

- 检索出 10 个 → 只精读前 3 个
- 明显不相关的直接丢，不要硬凑
- **跳过自己**：搜到 `skill-lifecycle` 或 `research-first` 时直接排除 —— 它们是管理工具，不解决具体业务任务
- 一个都搜不到 → 换个说法再搜一次，还不行就是真没有

**为什么用 BM25 不用向量**：零依赖，装得上。代价是不懂同义词 —— 搜"做PPT"命中不了只写"演示文稿"的技能。这个缺口靠人工判断补。

---

## 第二步：判断怎么响应

```
用户提需求
   │
   ├─ 本地有对口技能？
   │     ├─ 有 → 说一行，直接干，记账           【不打扰】
   │     └─ 没有 ↓
   │
   ├─ 市场有达标的？
   │     ├─ 有 → 问一句"装吗"                    【问一次】
   │     └─ 没有 ↓
   │
   └─ 直接从零做，不要多说                        【沉默】
```

### 三条响应档位

| 档位 | 场景 | 怎么说 |
|---|---|---|
| **静默采用** | 本地明确有对口技能 | `我用 xxx 来做，按它的规范走。` 然后**立刻开始** |
| **提议安装** | 本地没有，市场有达标的 | `市场有 xxx（2.3 万安装，MIT 协议），要装吗？` 然后**停下等回答** |
| **完全沉默** | 都没有 | 什么都别说，直接做 |

**句式跟行业无关**，这几个都是同一种写法：

- 「帮我给这个小程序加个云函数」→ `用 mini-program-development 来做，按它的规范走。`
- 「把这份合同的违约条款挑出来」→ `用 contract-review 过一遍，重点看赔偿和解除条件。`
- 「把这批销售数据做成月度分析」→ `用 sheet-analysis 跑，最后出图。`
- 「下周家长会做个 PPT」→ `用 slides-builder 做，先出大纲给你看。`

**红线**：静默档绝不能写成"要我按它的规范来吗？"——加了问号就变成打扰。

---

## 第三步：缺的从市场补

只有需要时才联网。用 `npx skills` 系（需 Node 22.20+）：

```bash
npx skills find <关键词>
```

### 推荐门槛（硬性）

| 指标 | 门槛 | 说明 |
|---|---|---|
| 安装量 | **≥ 1000** | 低于 100 的一律不推荐 |
| GitHub star | **≥ 100** | 仓库 star 数 |
| 许可证 | **必须有** | 无 LICENSE 文件的直接排除 |

> 数字来自 Vercel `find-skills` 的官方建议（"Prefer skills with 1K+ installs.
> Be cautious with anything under 100."），可直接沿用。

**一个都不达标**：直说"没有达标的现成技能"，然后从零做。绝不为了凑数推荐垃圾。

安装前必须展示：**技能名 + 用途 + 安装量 + 许可证 + 来源仓库**。

---

## 第四步：整条业务线怎么配（项目管理）

单技能只能干一段活。用户要的是「做个完整的小程序」「办一场活动」「出一份年度报告」—— 这类事都需要从规划到交付的一整套。

**任何行业都一样，只是阶段名不同。**

### 先判断要不要拆阶段

| 任务规模 | 怎么处理 |
|---|---|
| 改字段、调样式、修 bug | **不拆**。单个技能够了，拆是过度设计 |
| 做完整功能 / 项目 / 业务线 | 拆阶段 |

**标准**：需要 3 个以上不同工种的活吗？是 → 拆。

### 拆的流程

```bash
python scripts/workflow.py                 # 看支持哪几种流程
python scripts/workflow.py mini-program    # 阶段视角：哪步有、哪步缺
python scripts/workflow.py mini-program --matrix   # 技能视角：谁覆盖最多
```

流程定义在 `references/workflows.json`，内置 11 种：3 种通用工作方法（活动策划、课程培训、调研汇报）
+ 7 种技术流程 + 1 个兜底框架 `universal`。

**没有匹配的流程怎么办**：财务、法务、人事、教学、运营这类任务，直接用 `universal`
（摸清需求 → 找方案 → 动手做 → 检查 → 交付）。五步够用。

**不要硬套技术流程，也不要替用户编造行业术语。** 外行装懂行，一眼被看穿。

**用户可以自己加** —— 见文件顶部的 `_template`，复制改 key 和 stages 就行。

**脚本给的候选必须逐个复核。** 关键词只做粗筛，名字带 design 的不一定是设计技能。

### 四种覆盖情况

| 情况 | 判断 | 怎么办 |
|---|---|---|
| **一步都没有** | 全阶段缺口 | 找整套。**单个技能能覆盖大部分就只推那一个**，别硬凑 |
| **有一部分** | 部分有部分缺 | 本地先用，缺的从市场补，拼成完整链路 |
| **全都有** | 零缺口 | 只推本地，一个都不下载 |
| **有但重叠** | 同阶段 2 个以上 | **选一个**，两套规范会打架 |

**还要看两种**：
- 技能过期（超 6 个月没更新 / 描述短到看不出干什么）→ 当半缺口，建议替换
- 缺口补不上 → 直说"这两步得自己写"，不拿不相关的凑

### 至少给三条方案

```
【A 最省事】全用本地 → 但有几步要自己来
【B 补齐短板】多装 N 个 → 全阶段齐
【C 一个顶多个】只装 1 个 → 某些阶段不够细
```

每条必须写清：用哪些技能、哪些本地现成、要装几个、哪些还空着。

---

## 第五步：记账

用过某个技能后：

```bash
python scripts/manage.py use <技能名>
```

用户说"以后别推这个"：

```bash
python scripts/manage.py snooze <技能名>
```

簿记写进 `state.json` 的 `used` / `last_used`，重扫时不会丢。

---

## 第六步：沉淀

**这是最值钱的一步**：让用户第二次不用从零讲。

### 只在满足全部条件时才提议

| 条件 | 判断方式 |
|---|---|
| 同一类工作出现过 **≥2 次** | 看本轮对话 + `state.json` 的使用记录 |
| 这次的做法有 **≥3 个步骤** | 一步能做完的不值得存 |
| 有**可复用的判断或参数** | 例如"报告必须包含哪几节" |

**不满足就一个字都别提。** 每次任务都问会烦死人。

### 提议的话术

> 这套流程你最近做过两次了。要不要存成一个技能？下次一句话就能调。
> （我先写个草稿给你看，你确认了才存）

### 写草稿的规矩

- 描述必须写成**"什么时候用"**，不是"我是什么"
  - 好：`当需要把测试结果整理成周报时使用`
  - 差：`一个强大的测试报告生成器`
- 写完先给用户看，确认后才落地
- 落地时写上创建日期，方便以后判断是否过时

---

## 管家维护（低频但必需）

### 更新检查

```bash
python scripts/update.py              # 远端 + 本地
python scripts/update.py --local-only # 不联网，只看多久没动
```

- 远端那条调 `npx skills check`，没装 Node 就自动跳过
- 本地那条列出超过 90 天没更新的（`--stale 60` 可改）

### 归档吃灰的

```bash
python scripts/manage.py list --filter=unused    # 从没用过的
python scripts/manage.py archive <名字>          # 打归档标记
```

**归档只打标记，不动文件。** 要真删自己手动处理 —— 删东西永远不自动化。

### 启用 / 停用

```bash
python scripts/manage.py disable <名字>   # 停用：检索和推荐都跳过它
python scripts/manage.py enable <名字>
```

### 备份 / 迁移（换电脑必备）

```bash
python scripts/backup.py export                # 只导清单（几十 KB）
python scripts/backup.py export --with-files   # 连技能文件一起打包
python scripts/backup.py import <zip> --dry-run  # 先看会恢复什么
python scripts/backup.py import <zip>
```

换电脑流程：旧机器 `export` → 拷 zip → 新机器装好工具 → `import` → `discover.py` 扫描补齐。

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

新建技能时优先放 `~/.agents/skills/`，一份能覆盖好几个工具。

---

## 隐私声明

- 只读技能目录里的 `SKILL.md`，**不读用户的代码、文档、对话内容**
- 清单和索引存本地，**不上传任何地方**
- 只有用户明确要求"找新技能"时才联网
- 卸载 = 删掉技能目录，运行数据在 `~/.skill-lifecycle/`，一并删掉即可

---

## 常见问题

**Q: 扫描慢吗？**
A: 很快。44 个技能实测 32 毫秒，所以每次直接扫，不搞缓存跳过。

**Q: 每次都会跳出来说话吗？**
A: 不会。本地有技能最多一行，没有时完全沉默。只有要装东西才问。

**Q: 没装 Node 怎么办？**
A: 扫描、检索、推荐、备份全部照常，只有"下载新技能"和"远端更新检查"用不了。

**Q: 检索搜不到怎么办？**
A: BM25 只认字面。换个说法再搜；还不行就是本地真没有。别硬凑。
