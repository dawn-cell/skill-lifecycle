#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
report.py —— 读 state.json，输出人话版技能总账。

诊断：目录缺失、重复安装、描述不合格、长期未动、只有英文没中文。
不联网，只读本地清单。

区分两个数：有效技能数（磁盘上真的在）和历史记录数（含已缺失的）。
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import STATE_FILE, STALE_DAYS, DESC_TOO_LONG  # noqa: E402

MIN_DESC = 30        # 描述短于这个长度，AI 很难判断何时该用
MAX_DESC = DESC_TOO_LONG   # 和存储上限配套，否则这个检查永远是死的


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
    present = [s for s in skills if not s.get("missing")]
    gone = [s for s in skills if s.get("missing")]
    scanned = (state.get("scanned_at") or "")[:10]
    age = days_since(scanned)

    dups = state.get("duplicates") or {}
    if dups and "same_platform" not in dups:
        # 兼容旧结构：以前 duplicates 直接是 {名字: [平台...]}
        dups = {"cross_platform": dups, "same_platform": {}}

    report = {
        "total_records": len(skills),
        "total_active": len(present),
        "missing_count": len(gone),
        "scanned_at": scanned,
        "scan_age_days": age,
        "stale_scan": age is not None and age > 7,
        "platforms": state.get("platforms", {}),
        "dup_cross": dups.get("cross_platform", {}),
        "dup_same": dups.get("same_platform", {}),
        "no_desc": [],
        "short_desc": [],
        "long_desc": [],
        "english_only": [],
        "stale": [],
        "hidden": [],
        "missing": [],
    }

    for s in skills:
        label = f"{s['name']} ({s['platform']})"
        if s.get("missing"):
            report["missing"].append(f"{label}   {s.get('path', '')}")
            continue

        en = (s.get("description") or "").strip()
        zh = (s.get("description_zh") or "").strip()
        longest = max(len(en), len(zh))

        if not en and not zh:
            report["no_desc"].append(label)
        elif longest < MIN_DESC:
            report["short_desc"].append((label, longest))
        elif longest > MAX_DESC:
            report["long_desc"].append((label, longest))

        if en and not zh and not has_cjk(en):
            report["english_only"].append(label)

        if s.get("disabled"):
            report["hidden"].append(f"{label} 停用")
        elif s.get("archived"):
            report["hidden"].append(f"{label} 归档")

        d = days_since(s.get("mtime", ""))
        if d is not None and d > STALE_DAYS:
            report["stale"].append((label, d))

    return report


def print_report(r):
    print("=" * 56)
    if r["missing_count"]:
        print(f"  技能总账   有效 {r['total_active']} 个"
              f"（另有 {r['missing_count']} 条已缺失的历史记录）")
    else:
        print(f"  技能总账   共 {r['total_active']} 个，"
              f"分布 {len(r['platforms'])} 个平台")
    print("=" * 56)

    if r.get("stale_scan"):
        print(f"\n[过期] 上次扫描是 {r['scanned_at']}（{r['scan_age_days']} 天前）")
        print("   技能可能已经增删过，建议先重跑 discover.py")
    elif r.get("scanned_at"):
        print(f"\n  上次扫描：{r['scanned_at']}（{r['scan_age_days']} 天前）")

    for plat, meta in r["platforms"].items():
        print(f"  {plat:<16} {meta['count']:>3} 个")

    if r["missing"]:
        print(f"\n[缺失] {len(r['missing'])} 个技能目录不在了")
        print("   记录保留着，但不参与检索和覆盖计算。放回目录后重扫会自动恢复")
        for x in r["missing"][:8]:
            print(f"   {x}")
        if len(r["missing"]) > 8:
            print(f"   …… 还有 {len(r['missing']) - 8} 个")

    if r["dup_cross"]:
        print(f"\n[重复-跨平台] {len(r['dup_cross'])} 组，同一个名字装在不同工具里")
        for name, plats in r["dup_cross"].items():
            print(f"   {name}  ->  {', '.join(plats)}")

    if r["dup_same"]:
        print(f"\n[重复-同平台] {len(r['dup_same'])} 组，同一工具里有多个同名技能")
        print("   通常是目录名不同但 SKILL.md 里的 name 一样")
        for name, items in r["dup_same"].items():
            print(f"   {name}")
            for i in items:
                print(f"      [{i['platform']}] {i['path']}")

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
        print(f"\n[提示] {len(r['english_only'])} 个只有英文描述，没有中文版")
        print("   不影响英文提问，中文提问命中率会低一些")
        for x in r["english_only"][:8]:
            print(f"   {x}")

    if r["hidden"]:
        print(f"\n[状态] {len(r['hidden'])} 个被停用或归档，不参与检索和推荐")
        for x in r["hidden"][:8]:
            print(f"   {x}")

    if r["stale"]:
        print(f"\n[可疑] {len(r['stale'])} 个超过 {STALE_DAYS} 天没动过，可能已经过时")
        for x, d in r["stale"]:
            print(f"   {x}  {d} 天")

    print("\n" + "-" * 56)
    total_issue = (len(r["no_desc"]) + len(r["short_desc"]) + len(r["long_desc"])
                   + len(r["dup_cross"]) + len(r["dup_same"])
                   + len(r["english_only"]) + len(r["stale"])
                   + len(r["missing"]))
    if total_issue == 0:
        print("  没有发现明显问题。")
    else:
        print(f"  合计 {total_issue} 处，优先修「缺失」「致命」和「重复」。")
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
