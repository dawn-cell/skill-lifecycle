#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
update.py —— 检查哪些技能该更新了。

用法：
  python update.py                同时查远端和本地
  python update.py --local-only   只看本地多久没动过（不联网）
  python update.py --stale 90     自定义"多久算旧"的天数，默认 90

两条线：
  1. 远端：调用 npx skills check（需要 Node 22.20+，没有就跳过）
  2. 本地：列出超过 N 天没更新的技能 —— 有些技能根本查不到来源，只能靠这个
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

STATE_FILE = (Path(os.environ.get("SKILL_LIFECYCLE_HOME")
                   or (Path.home() / ".skill-lifecycle")) / "state.json")


def days_since(date_str):
    try:
        t = time.mktime(time.strptime(date_str, "%Y-%m-%d"))
        return int((time.time() - t) / 86400)
    except (ValueError, TypeError):
        return None


def check_remote():
    npx = shutil.which("npx")
    if not npx:
        print("[远端] 没找到 npx，跳过。装 Node.js 22.20+ 后可查。")
        return
    print("[远端] 正在调用 npx skills check ...")
    try:
        r = subprocess.run(f'"{npx}" skills check',
                           shell=True, capture_output=True, text=True, timeout=90)
        out = (r.stdout or "").strip()
        err = (r.stderr or "").strip()
        if out:
            print(out)
        elif err:
            print(f"没拿到结果：{err[:300]}")
        else:
            print("没有输出，可能全部已是最新。")
    except subprocess.TimeoutExpired:
        print("[远端] 超时（90 秒），网络可能不通，跳过。")
    except Exception as e:
        print(f"[远端] 调用失败：{e}")


def check_local(stale_days):
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    skills = state.get("skills", [])
    if not skills:
        print("清单是空的。")
        return

    rows = []
    for s in skills:
        age = days_since(s.get("mtime", ""))
        if age is not None and age >= stale_days:
            rows.append((age, s))
    rows.sort(key=lambda x: -x[0])

    print(f"\n[本地] 超过 {stale_days} 天没更新过的：{len(rows)} 个")
    if not rows:
        print("  没有。都挺新。")
        return
    for age, s in rows[:15]:
        tags = []
        # 只有 hook 采到过数据时，0 次才是"没用过"；否则是"不知道"
        if s.get("used_source") == "hook" and not s.get("used"):
            tags.append("观察期内未使用")
        elif s.get("used_source") == "none":
            tags.append("使用情况未知")
        if s.get("archived"):
            tags.append("已归档")
        tag = f"  [{'/'.join(tags)}]" if tags else ""
        print(f"  {s['name']:<30} {age:>4} 天  [{s['platform']}]{tag}")
    if len(rows) > 15:
        print(f"  …… 还有 {len(rows) - 15} 个")

    print("\n  建议：很久没动、且确实没用过的，可以考虑归档（manage.py archive）。")
    print("  注意：标「使用情况未知」的是没配采集 hook，不代表没被用过。")


def main():
    argv = sys.argv[1:]
    local_only = "--local-only" in argv

    stale = 90
    if "--stale" in argv:
        i = argv.index("--stale")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            stale = int(argv[i + 1])

    if not local_only:
        check_remote()
    check_local(stale)


if __name__ == "__main__":
    main()
