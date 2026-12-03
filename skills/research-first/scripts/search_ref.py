#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
search_ref.py —— 找可参考的开源实现，并按许可证分级。

用法：
  python scripts/search_ref.py "微信小程序 云函数"
  python scripts/search_ref.py "python pdf parser" --min-star 200 --limit 5

规则：
  - 无 LICENSE 文件的仓库 -> 直接排除
  - GPL / AGPL           -> 标红，提示传染性
  - MIT / Apache / BSD   -> 可用
不下载任何代码，只做检索和分级。
"""

import json
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com/search/repositories"

# 许可证分级：safe 可直接参考，caution 有传染性，excluded 不可用
SAFE = {"mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "isc", "mpl-2.0", "unlicense"}
CAUTION = {"gpl-2.0", "gpl-3.0", "agpl-3.0", "lgpl-2.1", "lgpl-3.0", "gpl-2.0-only", "gpl-3.0-only"}


def grade(spdx):
    """把 SPDX 标识映射成三级风险。"""
    if not spdx:
        return "excluded", "无许可证，不可用"
    s = spdx.lower()
    if s in SAFE:
        return "safe", "可参考"
    if s in CAUTION:
        return "caution", "传染性协议，商用慎用"
    return "unknown", "许可证待人工确认"


def search(query, min_star=100, limit=5):
    params = {
        "q": f"{query} stars:>={min_star}",
        "sort": "stars",
        "order": "desc",
        "per_page": str(limit),
    }
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "skill-lifecycle-research-first",
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"error": str(e)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("用法: python scripts/search_ref.py <关键词> [--min-star 100] [--limit 5]")
        sys.exit(1)

    query = args[0]
    min_star = 100
    limit = 5
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--min-star" and i + 1 < len(argv):
            min_star = int(argv[i + 1])
        if a == "--limit" and i + 1 < len(argv):
            limit = int(argv[i + 1])

    data = search(query, min_star, limit)
    if "error" in data:
        print(f"检索失败：{data['error']}")
        print("（GitHub 未登录时限速 10 次/分钟，稍等再试）")
        sys.exit(1)

    items = data.get("items", [])
    if not items:
        print(f'没有找到 star >= {min_star} 的「{query}」相关仓库。')
        print("→ 老老实实从零写，别硬凑参考。")
        return

    print(f'「{query}」找到 {len(items)} 个候选（按 star 排序）\n')
    usable = 0
    for it in items:
        lic = it.get("license") or {}
        level, note = grade(lic.get("spdx_id"))
        name = it["full_name"]
        stars = it["stargazers_count"]
        updated = (it.get("pushed_at") or "")[:10]
        desc = (it.get("description") or "").strip()[:70]

        flag = {"safe": "[可用]", "caution": "[慎用]", "excluded": "[排除]", "unknown": "[待查]"}[level]
        print(f"{flag} {name}   ⭐{stars}   {lic.get('spdx_id') or 'NONE'}   {updated}")
        print(f"       {desc}")
        print(f"       {note}   {it['html_url']}")
        if level == "safe":
            usable += 1
        print()

    print("-" * 50)
    if usable:
        print(f"{usable} 个可直接参考。用时记得：只借思路，别整段复制。")
    else:
        print("没有可直接使用的（要么传染性协议，要么没许可证）。")
        print("→ 建议只读思路自己实现，或换关键词再搜。")


if __name__ == "__main__":
    main()
