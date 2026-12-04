#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
collect.py —— 把 usage.log 里的真实调用记录汇总进 state.json。

用法：
  python collect.py              汇总并回写 state.json
  python collect.py --report     只看统计，不回写
  python collect.py --days 30    只统计最近 N 天（默认全部）
  python collect.py --json       机器可读

数据来源是 hooks/usage-log.py 记录的真实调用。没配 hook 时日志是空的，
此时会明确告诉你"没有真实数据"，而不是拿手动记账的数字冒充。

state.json 里会写这些字段：
  used         全量真实调用次数（来自 hook）
  used_Nd      最近 N 天的次数（--days 时写入，不覆盖 used）
  used_source  "hook" / "none"

没有手动记账 —— manage.py 里已经删掉 use 命令。
手动记的数字和真实调用混在一起，会让「哪些在用」重新变成假结论。
"""

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import HOME, STATE_FILE  # noqa: E402

LOG = HOME / "usage.log"


def read_log(days=None):
    """读日志，返回 {技能名: [时间戳, ...]}。"""
    if not LOG.exists():
        return {}
    cutoff = None
    if days:
        cutoff = time.time() - days * 86400

    hits = defaultdict(list)
    try:
        with open(LOG, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                name = rec.get("skill")
                ts = rec.get("ts", "")
                if not name:
                    continue
                if cutoff:
                    try:
                        t = time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%S"))
                    except ValueError:
                        continue
                    if t < cutoff:
                        continue
                hits[name].append(ts)
    except OSError:
        return {}
    return dict(hits)


def summarize(hits):
    rows = []
    for name, stamps in hits.items():
        stamps.sort()
        rows.append({
            "name": name,
            "count": len(stamps),
            "first": stamps[0],
            "last": stamps[-1],
        })
    rows.sort(key=lambda x: -x["count"])
    return rows


def write_back(rows, days=None):
    """把真实调用次数写回 state.json。

    days 为 None 时写全量到 used；指定天数时写进 used_30d 之类的窗口字段，
    绝不覆盖 used —— 否则「--days 30」一次就把长期统计冲掉了。
    """
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        return 0
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    by_name = {}
    for r in rows:
        by_name[r["name"]] = r

    updated = 0
    for s in state.get("skills", []):
        r = by_name.get(s["name"])
        if r:
            if days:
                s[f"used_{days}d"] = r["count"]
            else:
                s["used"] = r["count"]
                s["last_used"] = r["last"][:10]
            s["used_source"] = "hook"
            updated += 1
        elif not s.get("used_source"):
            s["used_source"] = "none"

    state["usage_collected_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    return updated


def main():
    argv = sys.argv[1:]
    days = None
    if "--days" in argv:
        i = argv.index("--days")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            days = int(argv[i + 1])

    hits = read_log(days)
    rows = summarize(hits)

    if "--json" in argv:
        print(json.dumps({"rows": rows, "total_calls": sum(r["count"] for r in rows)},
                         ensure_ascii=False, indent=2))
        return

    if not rows:
        print("还没有真实使用记录。")
        print(f"日志位置：{LOG}")
        print("\n原因通常是没配采集 hook。配置方法见 references/collect.md。")
        print("在配好之前，used 只能靠 manage.py use 手动记，那不代表真实使用。")
        return

    span = f"最近 {days} 天" if days else "全部记录"
    total = sum(r["count"] for r in rows)
    print(f"真实调用记录（{span}）：{total} 次，涉及 {len(rows)} 个技能\n")
    for r in rows[:20]:
        print(f"  {r['name']:<32} {r['count']:>4} 次   最后 {r['last'][:10]}")
    if len(rows) > 20:
        print(f"  …… 还有 {len(rows) - 20} 个")

    if "--report" in argv:
        return

    n = write_back(rows, days)
    scope = f"（写入 used_{days}d）" if days else "（写入 used）"
    print(f"\n已回写 state.json：{n} 个技能的使用次数来自真实记录{scope}")


if __name__ == "__main__":
    main()
