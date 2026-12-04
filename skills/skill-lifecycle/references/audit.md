# 体检细则（audit）

技能管家怎么判断一个技能"该留、该改、该扔"。

---

## 三个状态位，含义不同

| 状态 | 含义 | 影响 |
|---|---|---|
| `snoozed` | 别再主动推荐 | 检索默认跳过，加 `--include-snoozed` 能搜到 |
| `disabled` | 停用 | 检索、覆盖率、报告都当它不存在 |
| `archived` | 归档 | 同停用，额外记一个归档日期 |

**共同点**：都只改 `state.json` 里的标记，**不动文件**。删东西永远交给人手动做。

代码里由 `_config.is_active()` 和 `_config.is_recommendable()` 统一定义，四个脚本共用，不要各写一份。

---

## 体检看六项

跑 `python scripts/report.py`，输出分这几类：

| 类别 | 判据 | 严重度 |
|---|---|---|
| **重复** | 同名技能装在 2 个以上平台 | 高。改一个另一个不变 |
| **无描述** | `description` 和 `description_zh` 都为空 | 高。AI 永远不会主动用它 |
| **描述过短** | 最长的那段 < 30 字 | 中。很难判断何时该用 |
| **描述过长** | 最长的那段 > 600 字 | 低。挤占上下文 |
| **只有英文** | 有英文没中文，且英文里无中文 | 低。中文提问命中率下降 |
| **陈旧** | `mtime` 超过 `STALE_DAYS`（90 天） | 低。可能已过时 |

阈值都在 `scripts/_config.py`，改一处全局生效。**不要**在脚本里另写一个数字。

---

## 诊断结果的用法

体检不是出一份报告就完事，要**转成动作建议**：

| 发现 | 建议话术 |
|---|---|
| 重复 | "`ppt-maker` 装在两个地方，改一个另一个不会变。留一处就行" |
| 无描述 | "`xxx` 没写描述，AI 永远不会主动用它。要补一句吗？" |
| 陈旧 + 没用过 | "`xxx` 半年没动过，也没用过。归档掉？"（只打标记，不删） |
| 只有英文 | "不影响用，但中文提问命中率低。要补中文描述吗？" |

**只说有把握的。** 没数据就写"未知"，不要拿猜测当结论。

---

## 维护操作

```bash
python scripts/manage.py list --filter=unused     # 从没用过的
python scripts/manage.py list --filter=archived   # 已归档的
python scripts/manage.py archive <名字> --platform <平台>
python scripts/manage.py disable <名字>
python scripts/manage.py enable <名字>
```

**重名技能必须指定 `--platform`**，否则脚本会停下来问——一次改多份多半不是用户想要的。

---

## 更新检查

```bash
python scripts/update.py                # 远端 + 本地
python scripts/update.py --local-only   # 不联网，只看多久没动
```

- 远端那条调 `npx skills check`，没装 Node 自动跳过，不报错
- 本地那条用 `STALE_DAYS` 判断

---

## 备份 / 迁移

```bash
python scripts/backup.py export                 # 只导清单（几十 KB）
python scripts/backup.py export --with-files    # 连技能文件一起打包
python scripts/backup.py import <zip> --dry-run # 先看会恢复什么
python scripts/backup.py import <zip> --restore-files
```

**定位说清楚**：这是给"不会用 Git 的人"的兜底，不是版本控制替代品。

打包时跳过 `__pycache__` / `.git` / `node_modules`。恢复时已存在且大小一致的文件直接跳过，否则几万个文件会等到超时。

**恢复会做防路径穿越校验**，解压后必须还在目标目录里。

换电脑流程：旧机器 `export` → 拷 zip → 新机器装好工具 → `import --restore-files` → `discover.py` 补齐。
