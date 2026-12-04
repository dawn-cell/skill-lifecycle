#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
preflight.py —— 发版前自检。跑一遍再打包，能挡住"改一半"的尴尬。

检查四件事：
  1. 两个 skill 的 version 是否一致
  2. 文档里提到的脚本是否真实存在
  3. 文档里有没有引用已删除的命令
  4. SKILL.md 的必需字段齐不齐

用法：
  python preflight.py
返回码 0 = 全过，1 = 有问题。
"""

import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRIPTS = BASE / "scripts"

# 已经从代码里删掉、文档里不该再出现的命令
REMOVED = {
    "manage.py use": "手动记账已移除，使用次数只认 hook 采集",
    "manage.py track": "track.py 已并入 manage.py",
}

problems = []


def read(p):
    return p.read_text(encoding="utf-8")


def check_versions():
    versions = {}
    for md in sorted(BASE.parent.rglob("SKILL.md")):
        text = read(md)
        m = re.search(r"^version:\s*(\S+)", text, re.M)
        versions[md.parent.name] = m.group(1) if m else None
    vals = set(versions.values())
    if None in vals:
        problems.append(f"有 skill 没写 version：{versions}")
    elif len(vals) > 1:
        problems.append(f"版本号不一致：{versions}")
    return versions


def check_scripts_exist():
    """文档里写的 scripts/xxx.py 必须真实存在。"""
    pat = re.compile(r"scripts/([A-Za-z0-9_]+\.py)")
    for md in list(BASE.rglob("*.md")) + [BASE.parent.parent / "README.md"]:
        if not md.exists():
            continue
        for name in set(pat.findall(read(md))):
            if not (SCRIPTS / name).exists():
                problems.append(f"{md.name} 提到 scripts/{name}，但文件不存在")


def check_removed_commands():
    for md in BASE.rglob("*.md"):
        text = read(md)
        for cmd, why in REMOVED.items():
            # 允许在"已删除"的说明句里出现
            for m in re.finditer(re.escape(cmd), text):
                ctx = text[max(0, m.start() - 40):m.end() + 40]
                if "删" in ctx or "移除" in ctx:
                    continue
                problems.append(f"{md.name} 还在用 `{cmd}`（{why}）")


def check_frontmatter():
    required = ("name", "description", "license", "version")
    for md in BASE.parent.rglob("SKILL.md"):
        meta = read(md)
        for k in required:
            if not re.search(rf"^{k}:", meta, re.M):
                problems.append(f"{md.parent.name}/SKILL.md 缺字段 {k}")


def main():
    versions = check_versions()
    check_scripts_exist()
    check_removed_commands()
    check_frontmatter()

    print(f"检查目录：{BASE.parent}")
    print(f"版本号：{versions}")
    print(f"脚本数：{len(list(SCRIPTS.glob('*.py')))}")

    if not problems:
        print("\n全部通过，可以打包。")
        return 0

    print(f"\n发现 {len(problems)} 个问题：")
    for p in problems:
        print(f"  - {p}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
