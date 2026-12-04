# 使用数据采集（collect）

**这是本工具和"清单工具"的唯一区别。**

---

## 为什么必须做这件事

**没有手动记账这条路。** 之前有个 `manage.py use` 命令让人手动记一笔，已经删掉了 —— 实际没人会主动跑它，留着只会让"哪些在用"这个结论重新变模糊。

结果就是 `used` 永远是 0，基于它做的"哪些吃灰""该删哪个"全是假结论。

真实数据只有一个来源：**在 AI 调用技能的那一刻自动记一笔。**

技术上靠 hook（宿主在工具执行后触发的外部脚本）。

---

## 怎么配

原理都一样：在宿主的 `PostToolUse` 事件上挂一个脚本，收到 `tool_name == Skill` 时写日志。

### WorkBuddy / Claude Code / CodeBuddy

编辑 `~/.workbuddy/settings.json`（或 `~/.claude/settings.json`），加：

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Skill|skill|skills",
        "hooks": [
          {
            "type": "command",
            "command": "python \"/绝对路径/skill-lifecycle/hooks/usage-log.py\"",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

**三处要改**：
1. `python` 换成你机器上的实际可执行文件（Windows 常是完整路径）
2. `/绝对路径/skill-lifecycle/hooks/usage-log.py` 换成真实路径
3. `matcher` 按宿主实际的工具名调整（先随便跑一次，看 `usage.log` 有没有写进来）

改完**重启宿主**才生效。

### 不支持的平台

有些宿主没有 hook 机制。此时：

- 扫描、检索、体检、备份照常可用
- **只有"真实使用数据"这一项不可用**
- 报告里会显示 `used_source: none`，代表"没有数据"，不代表"没用过"

**绝对不能**把 0 次解释成"这个技能没被用过"。没有数据和数据是 0 是两回事。

---

## 怎么验证配好了

配完 hook，正常用 AI 做一件事（让它调用任意技能），然后：

```bash
python scripts/collect.py --report
```

- 有输出 → 配好了
- 提示"还没有真实使用记录" → 没配上，检查路径和 matcher

日志文件在 `~/.skill-lifecycle/usage.log`，每行一条 JSON：

```json
{"ts": "2026-12-04T10:30:00", "skill": "weekly-report", "session": "abc", "cwd": "/project", "platform": "workbuddy"}
```

可以直接 `tail` 看有没有写进来。

---

## 汇总进清单

```bash
python scripts/collect.py              # 汇总并回写 state.json
python scripts/collect.py --days 30    # 只看最近 30 天
python scripts/collect.py --report     # 只看统计，不写
```

回写后 `state.json` 里会有三个字段：

| 字段 | 含义 |
|---|---|
| `used` | 真实调用次数（来自 hook） |
| `used_manual` | 手动记账次数 |
| `used_source` | `hook` / `manual` / `none` |

`report.py` 和 `workflow.py` 优先用 `used`，`none` 时会标"使用情况未知"而不是"没用过"。

**同名跨平台的限制**：日志只记技能名，不记平台。所以 `ppt-maker` 同时装在两个工具时，一次调用会给两份都记上。要精确到平台，得靠宿主传环境变量 `SKILL_LIFECYCLE_PLATFORM`——目前多数宿主不传，所以按"这个名字被用过"理解即可，别当成精确到路径的统计。

---

## 隐私

日志只记四样：**时间、技能名、会话 ID、工作目录**。

- 不记对话内容
- 不记技能参数
- 不记用户输入
- 全部存在本地 `~/.skill-lifecycle/`，不上传

会话 ID 只用于去重统计"多少次不同会话用过"，不做行为追踪。

---

## 采集失败不能影响用户

`usage-log.py` 里所有异常都被吞掉了。写日志失败、目录没权限、JSON 解析出错——**一律静默退出**。

**hook 是旁观者，不是参与者。** 它挂掉不能阻塞用户正在做的事，这是硬要求。
