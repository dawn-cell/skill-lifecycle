#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
search.py —— BM25 检索：按一句话需求，从已装技能里捞出最相关的几个。

用法：
  python search.py --build              重建索引
  python search.py "帮我做个 PPT"         检索，默认返回前 5 个
  python search.py "写测试" -k 3         指定返回数量
  python search.py "写测试" --json       机器可读
  python search.py "写测试" --include-snoozed   连被屏蔽的也搜

索引会自动保鲜：state.json 比 index.json 新时自动重建，不用手动 --build。

为什么用 BM25 不用向量：零依赖、装得上。代价是不懂同义词，
所以搜完必须由 AI 再按描述判断一次（SKILL.md 里规定的重排环节）。

中文按 2-gram 切（"幻灯片" → 幻灯/灯片），英文数字按整词切。
中英双语的技能两段描述都会被索引，中文查询能命中中文描述。
"""

import json
import math
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import STATE_FILE, INDEX_FILE, is_active  # noqa: E402

K1, B = 1.5, 0.75   # BM25 标准参数


def tokenize(text):
    text = (text or "").lower()
    tokens = []
    for m in re.finditer(r"[a-z0-9]+|[\u4e00-\u9fff]+", text):
        t = m.group()
        if re.fullmatch(r"[\u4e00-\u9fff]+", t):
            if len(t) == 1:
                tokens.append(t)
            else:
                tokens.extend(t[i:i + 2] for i in range(len(t) - 1))
        else:
            tokens.append(t)
    return tokens


def build(quiet=False):
    """从 state.json 重建索引。返回收录的技能数；清单不存在时返回 -1。"""
    if not STATE_FILE.exists():
        if not quiet:
            print("还没有技能清单，先运行 discover.py")
        return -1

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    docs, df = [], {}

    for s in state.get("skills", []):
        if not is_active(s):          # 停用/归档的不进索引
            continue
        # 名字加权：重复两遍。英文和中文描述都索引，中文查询才有得命中。
        text = " ".join([
            s["name"], s["name"],
            s.get("description") or "",
            s.get("description_zh") or "",
        ])
        toks = tokenize(text)
        if not toks:
            continue
        tf = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        for t in tf:
            df[t] = df.get(t, 0) + 1
        docs.append({
            "name": s["name"],
            "platform": s["platform"],
            "path": s.get("path", ""),
            "snoozed": bool(s.get("snoozed")),
            "desc": (s.get("description_zh") or s.get("description") or "")[:120],
            "len": len(toks),
            "tf": tf,
        })

    avgdl = sum(d["len"] for d in docs) / len(docs) if docs else 0
    idx = {
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n": len(docs),
        "avgdl": avgdl,
        "df": df,
        "docs": docs,
    }
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    if not quiet:
        print(f"索引已建：{len(docs)} 个技能 → {INDEX_FILE}")
    return len(docs)


def is_stale():
    """索引比清单旧，或者压根没有索引。"""
    if not INDEX_FILE.exists():
        return True
    if not STATE_FILE.exists():
        return False
    return STATE_FILE.stat().st_mtime > INDEX_FILE.stat().st_mtime


def search(query, k=5, include_snoozed=False):
    if is_stale():
        build(quiet=True)
    if not INDEX_FILE.exists():
        return [], 0

    idx = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    n, avgdl, df = idx["n"], idx["avgdl"], idx["df"]
    q_terms = set(tokenize(query))

    scored, blocked = [], 0
    for d in idx["docs"]:
        if d.get("snoozed") and not include_snoozed:
            # 先算分，如果本该命中就记一笔，最后告诉用户"有被屏蔽的相关项"
            blocked_score = 0.0
            for q in q_terms:
                f = d["tf"].get(q, 0)
                if f:
                    idf = math.log((n - df.get(q, 0) + 0.5) / (df.get(q, 0) + 0.5) + 1)
                    blocked_score += idf * (f * (K1 + 1)) / (f + K1 * (1 - B + B * d["len"] / avgdl))
            if blocked_score > 0:
                blocked += 1
            continue

        score = 0.0
        for q in q_terms:
            f = d["tf"].get(q, 0)
            if not f:
                continue
            idf = math.log((n - df.get(q, 0) + 0.5) / (df.get(q, 0) + 0.5) + 1)
            score += idf * (f * (K1 + 1)) / (f + K1 * (1 - B + B * d["len"] / avgdl))
        if score > 0:
            scored.append((score, d))

    scored.sort(key=lambda x: -x[0])

    # 同名技能可能装在多个平台，合并成一个结果，别占 Top-K 名额
    # 同平台也可能有多个同名目录，用 paths 记录实际份数
    merged, order = {}, []
    for s, d in scored:
        key = d["name"]
        if key not in merged:
            merged[key] = {
                "name": d["name"],
                "platforms": [d["platform"]],
                "paths": [d.get("path", "")],
                "desc": d["desc"],
                "score": round(s, 2),
            }
            order.append(key)
        else:
            merged[key]["platforms"].append(d["platform"])
            merged[key]["paths"].append(d.get("path", ""))
            merged[key]["score"] = max(merged[key]["score"], round(s, 2))

    return [merged[x] for x in order[:k]], blocked


def main():
    argv = sys.argv[1:]

    if "--build" in argv:
        if build() < 0:
            sys.exit(1)
        return

    q = [a for a in argv if not a.startswith("-") and not a.isdigit()]
    if not q:
        print(__doc__)
        sys.exit(1)
    query = " ".join(q)

    k = 5
    if "-k" in argv:
        i = argv.index("-k")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            k = int(argv[i + 1])

    include_snoozed = "--include-snoozed" in argv
    results, blocked = search(query, k, include_snoozed)

    if "--json" in argv:
        print(json.dumps({"results": results, "blocked": blocked},
                         ensure_ascii=False, indent=2))
        return

    if not results:
        print(f"没有匹配「{query}」的技能。")
        if blocked:
            print(f"但有 {blocked} 个被屏蔽（snoozed）的技能可能相关 —— "
                  f"加 --include-snoozed 可以看。")
        else:
            print("→ 要么本地确实没有，要么换个说法再搜（BM25 不懂同义词）。")
        return

    print(f"「{query}」匹配到 {len(results)} 个：\n")
    for i, r in enumerate(results, 1):
        plats = "、".join(dict.fromkeys(r["platforms"]))
        extra = f" ×{len(r['paths'])}" if len(r["paths"]) > 1 else ""
        print(f"{i}. {r['name']}   [{plats}{extra}]   相关度 {r['score']}")
        if r["desc"]:
            print(f"   {r['desc']}")
    if blocked:
        print(f"\n（另有 {blocked} 个被屏蔽的技能相关，加 --include-snoozed 可查看）")
    print("\n※ 相关度只反映字面重合，最终选哪个要按技能描述再判断一次。")


if __name__ == "__main__":
    main()
