#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manage.py —— 技能状态管理：记账、屏蔽、启用/禁用、归档。

用法：
  python manage.py snooze <技能名>       不再主动推荐（可撤销）
  python manage.py disable <技能名>      标记为停用
  python manage.py enable <技能名>       恢复启用
  python manage.py archive <技能名>      标记为归档（只打标记，不动文件）
  python manage.py list [--filter=archived|disabled|snoozed|unused|missing]
  python manage.py <动作> <技能名> --path <完整路径>    精确指定某一个

同名技能有多个时，用 --path 指定，不会一次改多份。
只改 state.json 里的状态位，绝不移动或删除技能文件。
"""

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import STATE_FILE, norm_path  # noqa: E402

# 注意：这里没有 use / 记账命令。
# 使用次数只认 hooks/usage-log.py 采到的真实调用，不提供手动记账。
# 手动记的数字和真实调用混在一起，会让「哪些在用」重新变成假结论。

ACTIONS = ("snooze", "unsnooze", "disable", "enable", "archive", "unarchive")


def load_state():
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(state):
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def find(state, name, plat=None, path=None):
    """按名字找，可选按平台和完整路径收窄。"""
    hits = []
    for s in state.get("skills", []):
        if name and s["name"] != name:
            continue
        if plat and s["platform"] != plat:
            continue
        if path and norm_path(s.get("path", "")) != norm_path(path):
            continue
        hits.append(s)
    return hits


def do_action(action, hits, today):
    for s in hits:
        if action == "snooze":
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
    elif flt == "missing":
        rows = [s for s in skills if s.get("missing")]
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
        print(f"用法: python manage.py {action} <技能名> [--platform <平台>]")
        sys.exit(1)

    name = args[0] if args else ""
    plat, path = None, None
    if "--platform" in argv:
        i = argv.index("--platform")
        if i + 1 < len(argv):
            plat = argv[i + 1]
    if "--path" in argv:
        i = argv.index("--path")
        if i + 1 < len(argv):
            path = argv[i + 1]
    elif len(args) > 1:
        plat = args[1]

    state = load_state()
    hits = find(state, name, plat, path)
    if not hits:
        print(f"没找到技能：{name}" + (f"（平台 {plat}）" if plat else ""))
        sys.exit(1)

    # 命中多条时列出来，让用户用 --path 精确指定，别默默改多份
    if len(hits) > 1 and not path:
        print(f"「{name}」匹配到 {len(hits)} 个，请用 --path 指定其中一个：")
        for h in hits:
            print(f"  [{h['platform']}] {h['path']}")
        print(f"\n例如：python manage.py {action} {name} --path \"{hits[0]['path']}\"")
        sys.exit(1)

    do_action(action, hits, time.strftime("%Y-%m-%d"))
    save_state(state)

    verb = {"snooze": "已屏蔽推荐", "unsnooze": "已恢复推荐",
            "disable": "已停用", "enable": "已启用",
            "archive": "已标记归档", "unarchive": "已取消归档"}[action]
    for s in hits:
        print(f"{verb}：{s['name']} ({s['platform']})")

    if action == "archive":
        print("提示：只是打了标记，文件没动。要真删自己手动处理。")


if __name__ == "__main__":
    main()
