# Skill Lifecycle

**Your AI tools install skills. Nothing manages them. This does.**

装了 30 个 AI 技能，却说不出其中 20 个是干什么的 —— 这个工具管这件事。

---

## 问题

你给 AI 装了一堆技能。有人推「写文案的」，有人推「做表格的」，有人推「审合同的」，还有人推「做 PPT 的」。

装完之后呢？

- **总量不知道**：到底装了多少个？在哪个工具里？换了电脑还记得清吗？
- **重复不知道**：同一个技能装了两遍，改了一个另一个不变
- **闲置不知道**：装完就没碰过的，占了多少？
- **该用哪个不知道**：真到干活时，还是从零把需求讲一遍

不管你是写代码、审合同、做报表、备课、运营活动还是管仓库 —— **问题都一样。**

现有的工具只管"装"（`npx skills`、各家市场），**没有工具管"装完之后"**。

这个项目补的就是这一段。

---

## 它是什么

**顾问 + 流程编排 + 管家，三位一体。**

| 角色 | 干什么 | 什么时候起作用 |
|---|---|---|
| **管家** | 清点、去重、体检、更新检查、归档、启用/禁用、备份迁移 | 定期整理 / 换电脑 |
| **顾问** | 按当前任务推荐本地已有的技能，缺的从市场补 | 每次开工 |
| **流程编排** | 把几个技能组织成一条能跑通的工作流 | 做完整项目时 |

一句话：**先看你有什么，再决定用什么，用完记得攒。**

---

## 它怎么跟你说话

**它不会每次都跳出来问“要不要用”。** 本地明明有对口技能时，它只说一行，然后直接开干：

| 你说 | 它说 |
|---|---|
| 帮我给这个小程序加个云函数 | 用 `mini-program-development` 来做，按它的规范走。*（然后动手）* |
| 帮我把这份合同的违约条款挑出来 | 用 `contract-review` 过一遍，重点看赔偿和解除条件。*（然后动手）* |
| 把这批销售数据做成月度分析 | 用 `sheet-analysis` 跑，最后出图。*（然后动手）* |
| 下周家长会要做个 PPT | 用 `slides-builder` 做，先出大纲给你看。*（然后动手）* |

**只有需要下载新东西时，它才会停下来问你一句。**

想主动看家底，说一句「**看看我的技能**」：

```
技能总账   共 24 个，分布 2 个平台
  claude-code       16 个
  cursor             8 个

[重复] ppt-maker 同时装在 claude-code 和 cursor
[警告] contract-reader 描述只有 18 字，AI 很难判断何时该用
[过期] 6 个超过 90 天没更新
```

---

## 能力清单

全部命令在**技能目录下的 `scripts/`** 里，纯 Python 标准库。

| 想干什么 | 命令 |
|---|---|
| 扫一遍家底 | `python scripts/discover.py` |
| 按需求找技能 | `python scripts/search.py "写测试用例"` |
| 体检报告 | `python scripts/report.py` |
| **汇总真实使用次数** | `python scripts/collect.py` |
| 别再推这个 | `python scripts/manage.py snooze <名字>` |
| 停用 / 启用 | `python scripts/manage.py disable/enable <名字>` |
| 归档吃灰的 | `python scripts/manage.py archive <名字>` |
| 查更新 | `python scripts/update.py` |
| 备份 / 恢复 | `python scripts/backup.py export` / `import <zip>` |
| 拆业务流程 | `python scripts/workflow.py <类型>` |

**没有手动记账命令。** 使用次数只认 hook 采集到的真实调用 —— 手动记的数字和真实调用混在一起，"哪些在用"就变成假结论了。

**换电脑**：旧机器 `export` → 拷 zip → 新机器 `import` → `discover.py` 补齐。

---

## 安装

```bash
npx skills add dawn-cell/skill-lifecycle
```

或手动：把仓库里的 `skills/skill-lifecycle/`（zip 包里是 `skill-lifecycle/`）整个目录放进你工具的技能目录。

| 工具 | 路径 |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| Cursor | `~/.cursor/skills/` |
| Gemini CLI | `~/.gemini/skills/` |
| CodeBuddy / WorkBuddy | `~/.codebuddy/skills/`、`~/.workbuddy/skills/` |
| DSH | `~/.dsh/skills/` |
| **多工具共用** | `~/.agents/skills/` ← 推荐 |

---

## 第一次用会看到什么

**装完不用填 API key，不用记命令。**

1. 正常跟 AI 说一句话，比如「帮我做个周报」
2. 它扫一遍你所有 AI 工具的技能目录（47 个技能实测 **37 毫秒**，**只读本地，不联网**）
3. 回你一句：「你有 N 个技能，其中 M 组重复，K 个目录已经不见了」
4. 然后就正常干活了

**关于「自动」的边界**：能不能每轮自动判断，取决于你用的宿主。Claude Code / WorkBuddy / CodeBuddy 支持自动加载；有些宿主需要你主动说一句「看看我的技能」。

**关于「真实使用数据」**：这需要额外配一次采集 hook，目前只在 Claude Code / WorkBuddy / CodeBuddy 上有方案。**没配 hook 时，报告会写「使用情况未知」，不会把 0 次当成没用过。** 配置方法见 `references/collect.md`。

### 三种用法，按需要挑

| 场景 | 你要做什么 |
|---|---|
| **正常干活** | 什么都不用做，它自己判断 |
| **想看看有什么** | 说一句「看看我的技能」 |
| **想整理** | 说「哪些技能没用过」「帮我把重复的清掉」 |

**没有必须背的命令。** 下面的 CLI 命令是给"想自己控制"的人用的，不是必需品。

---

## 设计上的四条线

**不打扰。** 本地有技能时最多说一行就开干，绝不问"要不要用"。把选择负担换成确认负担，等于没解决。

**不降标准。** 推荐技能的门槛：安装量 ≥1000、GitHub star ≥100、必须有 LICENSE。一个都不达标就直说没有，绝不拿不相关的凑数。

**不越界。** 只读技能目录里的 `SKILL.md`，不碰你的代码和文档，清单不上传。

**不删东西。** 归档只打标记，文件不动。删除永远交给人手动做。

---

## 为什么用 BM25 而不是向量检索

因为**装得上比效果好更重要**。

| | BM25 | 向量检索 |
|---|---|---|
| 依赖 | 零（标准库） | 几百 MB 模型 |
| 装失败的可能 | 几乎没有 | 网络、Python 版本、编译环境都可能失败 |
| 懂同义词 | ❌ | ✅ |

技能类工具的用户极没耐心，装一次失败就走了。所以选零依赖，代价是搜"做PPT"命中不了只写"演示文稿"的技能 —— 这个缺口靠 AI 读描述补。

---

## 兼容性

技能格式遵循 [Agent Skills 规范](https://skills.sh)，可在 70+ 个 AI 编程工具中使用。

**已验证不依赖**：Windows 专有 API、任何平台的专有工具、第三方 Python 库。

| 环境 | 要求 |
|---|---|
| Python | 3.8+（必需） |
| Node.js | 22.20+（仅"下载新技能"和"远端更新检查"需要，没有也能用其余功能） |

---

## 一个核心 + 一个配件

仓库里有两个独立技能，**分开安装互不影响**：

| 技能 | 定位 | 装不装 |
|---|---|---|
| **skill-lifecycle** | 核心。管你所有 AI 工具里已装的技能 | **必装** |
| **research-first** | 配件。从零动手前先查网上有没有现成方案，按许可证分级给出能不能抄的结论 | 可选 |

**只要核心**：

```bash
npx skills add dawn-cell/skill-lifecycle --skill skill-lifecycle
```

**两个都要**（会问你装哪个，也可以全选）：

```bash
npx skills add dawn-cell/skill-lifecycle
```

research-first 单独跑也能用，不依赖管家。

---

## License

MIT。见 [LICENSE](LICENSE)。
