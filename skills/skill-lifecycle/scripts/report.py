#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
report.py —— 读 state.json，输出人话版技能总账。

诊断四类问题：重复安装、描述不合格（触发不了）、长期未动、平台断层。
不联网，只读本地清单。
"""

import json
import os
import sys
import time
from pathlib import Path

STATE_FILE = (Path(os.environ.get("SKILL_LIFECYCLE_HOME")
                   or (Path.home() / ".skill-lifecycle")) / "state.json")

# 判定阈值
MIN_DESC = 30       # 描述短于这个长度，AI 很难判断何时该用
MAX_DESC = 600      # 描述过长会挤占上下文
STALE_DAYS = 180    # 超过半年没动过，视为可疑


def has_cjk(s):
    return any("\u4e00" <= ch <= "\u9fff" for ch in s)


def days_since(date_str):
    try:
        t = time.mktime(time.strptime(date_str, "%Y-%m-%d"))
        return int((time.time() - t) / 86400)
    except (ValueError, TypeError):
        return None


def build_report(state):
    skills = state.get("skills", [])
    scanned = (state.get("scanned_at") or "")[:10]
    age = days_since(scanned)
    report = {
        "total": len(skills),
        "scanned_at": scanned,
        "scan_age_days": age,
        "stale_scan": age is not None and age > 7,
        "platforms": state.get("platforms", {}),
        "duplicates": state.get("duplicates", {}),
        "no_desc": [],
        "short_desc": [],
        "long_desc": [],
        "english_only": [],
        "stale": [],
    }

    for s in skills:
        d = (s.get("description") or "").strip()
        label = f"{s['name']} ({s['platform']})"
        if not d:
            report["no_desc"].append(label)
        elif len(d) < MIN_DESC:
            report["short_desc"].append((label, len(d)))
        elif len(d) > MAX_DESC:
            report["long_desc"].append((label, len(d)))
        if d and not has_cjk(d):
            report["english_only"].append(label)

        age = days_since(s.get("mtime", ""))
        if age is not None and age > STALE_DAYS:
            report["stale"].append((label, age))

    return report


def print_report(r):
    print("=" * 56)
    print(f"  技能总账   共 {r['total']} 个，分布 {len(r['platforms'])} 个平台")
    print("=" * 56)

    if r.get("stale_scan"):
        print(f"\n[过期] 上次扫描是 {r['scanned_at']}（{r['scan_age_days']} 天前）")
        print("   技能可能已经增删过，建议先重跑 discover.py")
    elif r.get("scanned_at"):
        print(f"\n  上次扫描：{r['scanned_at']}（{r['scan_age_days']} 天前）")

    for plat, meta in r["platforms"].items():
        print(f"  {plat:<16} {meta['count']:>3} 个")

    if r["duplicates"]:
        print(f"\n[重复] {len(r['duplicates'])} 组，同一个技能装了好几处")
        for name, plats in r["duplicates"].items():
            print(f"   {name}  ->  {', '.join(plats)}")
        print("   建议：只留一处，其余删掉，否则改了这边那边不生效")

    if r["no_desc"]:
        print(f"\n[致命] {len(r['no_desc'])} 个没有描述，AI 永远不会主动用它")
        for x in r["no_desc"]:
            print(f"   {x}")

    if r["short_desc"]:
        print(f"\n[警告] {len(r['short_desc'])} 个描述太短（<{MIN_DESC} 字），很难被正确触发")
        for x, n in r["short_desc"]:
            print(f"   {x}  {n} 字")

    if r["long_desc"]:
        print(f"\n[提示] {len(r['long_desc'])} 个描述过长（>{MAX_DESC} 字），会挤占上下文")
        for x, n in r["long_desc"]:
            print(f"   {x}  {n} 字")

    if r["english_only"]:
        print(f"\n[提示] {len(r['english_only'])} 个只有英文描述（不影响使用，中文提问也能触发）")

    if r["stale"]:
        print(f"\n[可疑] {len(r['stale'])} 个超过 {STALE_DAYS} 天没动过，可能已经过时")
        for x, d in r["stale"]:
            print(f"   {x}  {d} 天")

    print("\n" + "-" * 56)
    total_issue = (len(r["no_desc"]) + len(r["short_desc"])
                   + len(r["long_desc"]) + len(r["duplicates"]))
    if total_issue == 0:
        print("  没有发现明显问题。")
    else:
        print(f"  合计 {total_issue} 处需要处理，优先修「致命」和「重复」。")
    print("=" * 56)


if __name__ == "__main__":
    if not STATE_FILE.exists():
        print("还没有清单，先运行：python scripts/discover.py")
        sys.exit(1)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    rep = build_report(state)
    if "--json" in sys.argv:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print_report(rep)
