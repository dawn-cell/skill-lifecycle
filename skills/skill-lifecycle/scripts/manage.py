#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manage.py —— 技能状态管理：记账、屏蔽、启用/禁用、归档。

用法：
  python manage.py use <技能名>          记一次使用
  python manage.py snooze <技能名>       不再主动推荐（可撤销）
  python manage.py disable <技能名>      标记为停用
  python manage.py enable <技能名>       恢复启用
  python manage.py archive <技能名>      标记为归档（只打标记，不动文件）
  python manage.py list [--filter=archived|disabled|snoozed|unused]

只改 state.json 里的状态位，绝不移动或删除技能文件。
"""

import json
import os
import sys
import time
from pathlib import Path

STATE_FILE = (Path(os.environ.get("SKILL_LIFECYCLE_HOME")
                   or (Path.home() / ".skill-lifecycle")) / "state.json")

ACTIONS = ("use", "snooze", "unsnooze", "disable", "enable", "archive", "unarchive")


def load_state():
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def find(state, name, plat=None):
    return [s for s in state.get("skills", [])
            if s["name"] == name and (plat is None or s["platform"] == plat)]


def do_action(action, hits, today):
    for s in hits:
        if action == "use":
            s["used"] = s.get("used", 0) + 1
            s["last_used"] = today
        elif action == "snooze":
            s["snoozed"] = True
        elif action == "unsnooze":
            s["snoozed"] = False
        elif action == "disable":
            s["disabled"] = True
        elif action == "enable":
            s["disabled"] = False
        elif action == "archive":
            s["archived"] = True
            s["archived_at"] = today
        elif action == "unarchive":
            s["archived"] = False
            s.pop("archived_at", None)


def print_list(state, flt):
    skills = state.get("skills", [])
    if flt == "archived":
        rows = [s for s in skills if s.get("archived")]
    elif flt == "disabled":
        rows = [s for s in skills if s.get("disabled")]
    elif flt == "snoozed":
        rows = [s for s in skills if s.get("snoozed")]
    elif flt == "unused":
        rows = [s for s in skills if not s.get("used")]
    else:
        rows = skills

    if not rows:
        print(f"没有符合条件的技能（筛选：{flt or '全部'}）")
        return

    print(f"共 {len(rows)} 个（筛选：{flt or '全部'}）\n")
    for s in sorted(rows, key=lambda x: x["name"]):
        flags = []
        if s.get("archived"):
            flags.append("归档")
        if s.get("disabled"):
            flags.append("停用")
        if s.get("snoozed"):
            flags.append("已屏蔽")
        tag = f"  [{'/'.join(flags)}]" if flags else ""
        print(f"  {s['name']:<32} {s['platform']}{tag}")


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        sys.exit(1)

    if argv[0] == "list":
        flt = ""
        for a in argv:
            if a.startswith("--filter="):
                flt = a.split("=", 1)[1]
        print_list(load_state(), flt)
        return

    action = argv[0]
    if action not in ACTIONS:
        print(f"不认识的命令：{action}")
        print("可用：" + "、".join(ACTIONS) + "、list")
        sys.exit(1)

    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print(f"用法: python manage.py {action} <技能名> [平台名]")
        sys.exit(1)

    name = args[0]
    plat = args[1] if len(args) > 1 else None

    state = load_state()
    hits = find(state, name, plat)
    if not hits:
        print(f"没找到技能：{name}" + (f"（平台 {plat}）" if plat else ""))
        sys.exit(1)

    do_action(action, hits, time.strftime("%Y-%m-%d"))
    save_state(state)

    verb = {"use": "已记账", "snooze": "已屏蔽推荐", "unsnooze": "已恢复推荐",
            "disable": "已停用", "enable": "已启用",
            "archive": "已标记归档", "unarchive": "已取消归档"}[action]
    for s in hits:
        extra = f" 累计 {s['used']} 次" if action == "use" else ""
        print(f"{verb}：{s['name']} ({s['platform']}){extra}")

    if action == "archive":
        print("提示：只是打了标记，文件没动。要真删自己手动处理。")


if __name__ == "__main__":
    main()
