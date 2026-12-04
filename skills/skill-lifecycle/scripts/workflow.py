#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
workflow.py —— 把任务拆成业务流程阶段，看本地技能能覆盖到哪一步。

用法：
  python workflow.py                      # 列出所有支持的工作流类型
  python workflow.py web-app              # 阶段视角：每个阶段有谁覆盖、缺哪些
  python workflow.py web-app --matrix     # 技能视角：每个技能能覆盖哪几个阶段
  python workflow.py web-app --json       # 机器可读

重要：关键词只做粗筛，命中结果必须由 AI 按技能描述再判一次语义。
英文关键词按整词匹配（build 里的 ui 不算），中文按子串匹配。
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import STATE_FILE, is_active  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
WF_FILE = BASE / "references" / "workflows.json"

MIN_SCORE = 3   # 名字命中算 3 分，描述命中算 1 分


def load_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def hit(keyword, text):
    """英文按整词匹配，中文按子串。避免 ui 误命中 build。"""
    k = keyword.lower()
    if re.fullmatch(r"[a-z0-9 +#.\-]+", k):
        return re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", text) is not None
    return k in text


def score_skill(skill, stage):
    name = (skill.get("name") or "").lower()
    # 中英两段描述都参与打分。只读英文的话，中文专有描述的技能会被误报成缺口。
    desc = ((skill.get("description") or "") + " " +
            (skill.get("description_zh") or "")).lower()
    score = 0
    for kw in stage.get("kw", []):
        if hit(kw, name):
            score += 3
        elif hit(kw, desc):
            score += 1
    return score


def analyze(wf_key, state, workflows):
    wf = workflows["workflows"][wf_key]
    # 停用和归档的技能不算覆盖，snoozed 仍算（只是不主动推荐）
    skills = [s for s in state.get("skills", []) if is_active(s)]

    # 通用流程只给框架，不做技能匹配 —— 关键词太泛，必然误伤
    match_skills = wf.get("match_skills", True)

    stages = wf["stages"]
    stage_map = []          # 阶段视角
    skill_map = []          # 技能视角

    if not match_skills:
        for stage in stages:
            stage_map.append({
                "key": stage["key"],
                "name": stage["name"],
                "status": "framework",
                "candidates": [],
            })
        return {
            "workflow": wf_key,
            "label": wf["label"],
            "total_stages": len(stages),
            "covered_stages": 0,
            "gaps": [],
            "universal": True,
            "stages": stage_map,
            "skills": [],
        }

    for stage in stages:
        cands = []
        for s in skills:
            sc = score_skill(s, stage)
            if sc >= MIN_SCORE:
                cands.append({
                    "name": s["name"],
                    "platform": s["platform"],
                    "score": sc,
                    "used": s.get("used", 0),
                })
        cands.sort(key=lambda x: (-x["score"], -x["used"]))
        stage_map.append({
            "key": stage["key"],
            "name": stage["name"],
            "status": "covered" if cands else "gap",
            "candidates": cands[:3],
        })

    # 反向索引：一个技能覆盖了哪几个阶段 —— 用来找"全能型"技能
    for s in skills:
        covers = []
        for stage in stages:
            if score_skill(s, stage) >= MIN_SCORE:
                covers.append(stage["name"])
        if covers:
            skill_map.append({
                "name": s["name"],
                "platform": s["platform"],
                "used": s.get("used", 0),
                "used_source": s.get("used_source"),
                "covers": covers,
                "cover_count": len(covers),
            })
    skill_map.sort(key=lambda x: -x["cover_count"])

    covered = sum(1 for s in stage_map if s["status"] == "covered")
    return {
        "workflow": wf_key,
        "label": wf["label"],
        "total_stages": len(stages),
        "covered_stages": covered,
        "gaps": [s["name"] for s in stage_map if s["status"] == "gap"],
        "stages": stage_map,
        "skills": skill_map,
    }


def print_list(workflows):
    print("支持的工作流类型：\n")
    for k, v in workflows["workflows"].items():
        print(f"  {k:<14} {v['label']}（{len(v['stages'])} 个阶段）")
        print(f"                 {v['hint']}")
    print("\n用法：python workflow.py <类型名> [--matrix]")


def print_stages(r):
    if r.get("universal"):
        print("=" * 58)
        print(f"  {r['label']}    五步框架")
        print("=" * 58)
        print("  只给框架，不推荐具体技能 —— 关键词太泛，硬匹配会误伤。")
        print("  照着这五步走，每一步用什么工具自己判断。\n")
        for i, st in enumerate(r["stages"], 1):
            print(f"  {i}. {st['name']}")
        print("\n  需要更细的阶段划分，可以在 workflows.json 里加自己的流程。")
        return

    print("=" * 58)
    print(f"  {r['label']}    阶段覆盖 {r['covered_stages']}/{r['total_stages']}")
    print("=" * 58)
    for st in r["stages"]:
        if st["status"] == "covered":
            # 同名技能可能装在多个平台，显示时去重
            seen, names = set(), []
            for c in st["candidates"]:
                if c["name"] in seen:
                    continue
                seen.add(c["name"])
                names.append(c["name"])
            print(f"  [有] {st['name']:<12} {'、'.join(names)}")
        else:
            print(f"  [缺] {st['name']:<12} ——")
    if r["gaps"]:
        print(f"\n缺口 {len(r['gaps'])} 个：{'、'.join(r['gaps'])}")


def print_matrix(r):
    print("=" * 58)
    print(f"  {r['label']}    技能 → 能覆盖哪几步")
    print("=" * 58)
    if not r["skills"]:
        print("  本地没有任何技能能覆盖这个流程。")
        return
    for s in r["skills"][:10]:
        # 只有真的有 hook 采集数据时，0 次才能说成"未使用"；否则是"不知道"
        if s.get("used_source") == "hook":
            tag = "" if s.get("used") else " (观察期内未使用)"
        elif s.get("used_source") == "none":
            tag = " (使用情况未知)"
        else:
            tag = ""
        print(f"  {s['name']}{tag}")
        print(f"     → {'、'.join(s['covers'])}")
    print("\n※ 一个技能覆盖越多阶段，越可能是'全能型'，优先考虑只推它一个。")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    as_matrix = "--matrix" in sys.argv

    if not WF_FILE.exists():
        print(f"找不到流程定义：{WF_FILE}")
        sys.exit(1)
    workflows = load_json(WF_FILE)

    if not args:
        print_list(workflows)
        sys.exit(0)

    key = args[0]
    if key not in workflows["workflows"]:
        print(f"没有这个工作流类型：{key}")
        print("可用：" + "、".join(workflows["workflows"].keys()))
        sys.exit(1)

    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)

    rep = analyze(key, load_json(STATE_FILE), workflows)

    if as_json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    elif as_matrix:
        print_matrix(rep)
    else:
        print_stages(rep)
        print("\n" + "-" * 58)
        print("再看技能视角：python workflow.py %s --matrix" % key)
