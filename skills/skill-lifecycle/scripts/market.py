#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
market.py —— 本地没有时，去 skills.sh 市场找现成的。

用法：
  python market.py "做 PPT"
  python market.py "合同审查" --min-install 1000
  python market.py "做 PPT" --verify      额外查 GitHub star 和许可证
  python market.py "做 PPT" --json        机器可读

数据来源：
  安装量 —— skills.sh 官方搜索接口（https://skills.sh/api/search）
  star / 许可证 —— GitHub REST API（只有加 --verify 才查，省限速）

只看本地时不要调这个脚本。它是"本地确实没有"之后的第二步。
"""

import json
import sys
import urllib.parse
import urllib.request

SEARCH_API = "https://skills.sh/api/search"
GH_API = "https://api.github.com/repos/"
TIMEOUT = 15
UA = "skill-lifecycle-market/1.0"

# 许可证分级：和 research-first 保持同一套口径
SAFE = {"mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "isc",
        "mpl-2.0", "unlicense"}
CAUTION = {"gpl-2.0", "gpl-3.0", "agpl-3.0", "lgpl-2.1", "lgpl-3.0",
           "gpl-2.0-only", "gpl-3.0-only"}


def grade_license(spdx):
    if not spdx:
        return "unknown", "未核验"
    s = spdx.lower()
    if s in SAFE:
        return "safe", "可用"
    if s in CAUTION:
        return "caution", "传染性，商用慎用"
    return "unknown", "待人工确认"


def http_json(url):
    req = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": UA,
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def search_market(query, limit=30):
    url = SEARCH_API + "?" + urllib.parse.urlencode({"q": query})
    data = http_json(url)
    return data.get("skills", [])[:limit]


def verify_github(source):
    """查仓库的 star 和许可证。source 形如 'owner/repo'。"""
    try:
        d = http_json(GH_API + source)
        lic = (d.get("license") or {}).get("spdx_id")
        return {
            "stars": d.get("stargazers_count"),
            "license": lic,
            "pushed_at": (d.get("pushed_at") or "")[:10],
        }
    except Exception as e:
        return {"error": str(e)[:80]}


def main():
    argv = sys.argv[1:]
    q = [a for a in argv if not a.startswith("-") and not a.isdigit()]
    if not q:
        print(__doc__)
        sys.exit(1)
    query = " ".join(q)

    min_install = 1000
    if "--min-install" in argv:
        i = argv.index("--min-install")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            min_install = int(argv[i + 1])

    verify = "--verify" in argv

    try:
        raw = search_market(query)
    except Exception as e:
        print(f"搜索失败：{e}")
        print("检查网络，或者换个关键词再试。")
        sys.exit(1)

    if not raw:
        print(f"市场里没有「{query}」相关的技能。")
        print("→ 老实从零做，或者换个说法再搜。")
        return

    # 按安装量排序，只留达标的
    hit = [s for s in raw if (s.get("installs") or 0) >= min_install]
    hit.sort(key=lambda x: -(x.get("installs") or 0))

    if "--json" in argv:
        out = []
        for s in hit[:5]:
            rec = dict(s)
            if verify:
                rec["github"] = verify_github(s["source"])
            out.append(rec)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    print(f"「{query}」共搜到 {len(raw)} 个，安装量 ≥{min_install:,} 的有 {len(hit)} 个\n")

    if not hit:
        print("一个都没到门槛。")
        print(f"最高的才 {max((s.get('installs') or 0) for s in raw):,} 次安装。")
        print("→ 不推荐装。要么从零做，要么换个关键词再搜。")
        return

    for i, s in enumerate(hit[:5], 1):
        print(f"{i}. {s['source']}@{s['skillId']}")
        line = f"   安装量 {s['installs']:,}"
        if verify:
            gh = verify_github(s["source"])
            if "error" in gh:
                line += "   star 未核验"
            else:
                level, note = grade_license(gh.get("license"))
                line += f"   ⭐{gh.get('stars')}   {gh.get('license') or 'NONE'}（{note}）"
                line += f"   最后更新 {gh.get('pushed_at')}"
        print(line)
        print(f"   装：npx skills add {s['source']} --skill {s['skillId']}")
        print()

    if not verify:
        print("※ 只查了安装量。要连 star 和许可证一起核，加 --verify（会调 GitHub API，有频率限制）。")
    print("※ 市场搜索是模糊匹配，相关度要自己看一眼。安装量高不等于符合你的用法。")


if __name__ == "__main__":
    main()
