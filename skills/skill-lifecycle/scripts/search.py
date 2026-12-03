#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
search.py —— BM25 检索：按一句话需求，从已装技能里捞出最相关的几个。

用法：
  python search.py --build         重建索引（技能有增减后跑一次）
  python search.py "帮我做个 PPT"    检索，默认返回前 5 个
  python search.py "写测试" -k 3    指定返回数量
  python search.py "写测试" --json  机器可读

为什么用 BM25 不用向量：零依赖、装得上。代价是不懂同义词，
所以搜完必须由 AI 再按描述判断一次（SKILL.md 里规定的重排环节）。

中文按 2-gram 切（"幻灯片" → 幻灯/灯片），英文数字按整词切。
"""

import json
import math
import os
import re
import sys
import time
from pathlib import Path

STATE_FILE = (Path(os.environ.get("SKILL_LIFECYCLE_HOME")
                   or (Path.home() / ".skill-lifecycle")) / "state.json")
INDEX_FILE = STATE_FILE.parent / "index.json"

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


def build():
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    docs, df = [], {}

    for s in state.get("skills", []):
        if s.get("disabled") or s.get("archived"):
            continue
        # 名字权重更高：名字重复两遍
        text = f"{s['name']} {s['name']} {s.get('description', '')}"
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
            "desc": (s.get("description") or "")[:120],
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
    print(f"索引已建：{len(docs)} 个技能 → {INDEX_FILE}")


def search(query, k=5):
    if not INDEX_FILE.exists():
        build()
    idx = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    n, avgdl, df = idx["n"], idx["avgdl"], idx["df"]
    q_terms = set(tokenize(query))

    scored = []
    for d in idx["docs"]:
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
    merged, order = {}, []
    for s, d in scored:
        key = d["name"]
        if key not in merged:
            merged[key] = {
                "name": d["name"],
                "platforms": [d["platform"]],
                "desc": d["desc"],
                "score": round(s, 2),
                "len": d["len"],
            }
            order.append(key)
        else:
            merged[key]["platforms"].append(d["platform"])
            merged[key]["score"] = max(merged[key]["score"], round(s, 2))

    return [merged[k] for k in order[:k]]


def main():
    argv = sys.argv[1:]

    if "--build" in argv:
        build()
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

    results = search(query, k)

    if "--json" in argv:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return

    if not results:
        print(f"没有匹配「{query}」的技能。")
        print("→ 要么本地确实没有，要么换个说法再搜（BM25 不懂同义词）。")
        return

    print(f"「{query}」匹配到 {len(results)} 个：\n")
    for i, r in enumerate(results, 1):
        plats = "、".join(r["platforms"])
        print(f"{i}. {r['name']}   [{plats}]   相关度 {r['score']}")
        if r["desc"]:
            print(f"   {r['desc']}")
    print("\n※ 相关度只反映字面重合，最终选哪个要按技能描述再判断一次。")


if __name__ == "__main__":
    main()
