#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
discover.py —— 扫描各 AI 编程工具的技能目录，生成统一清单 state.json。

只读文件系统，不联网、不上传、不改动任何技能。
仅扫描每个技能目录的第一层（skills/<name>/SKILL.md），不递归进 references。
"""

import json
import os
import sys
import time
from pathlib import Path

# 各平台技能目录（跨平台，用 ~ 展开）
PLATFORM_DIRS = {
    "claude-code":   "~/.claude/skills",
    "codebuddy":     "~/.codebuddy/skills",
    "workbuddy":     "~/.workbuddy/skills",
    "cursor":        "~/.cursor/skills",
    "codex":         "~/.codex/skills",
    "gemini-cli":    "~/.gemini/skills",
    "cline":         "~/.cline/skills",
    "windsurf":      "~/.codeium/windsurf/skills",
    "opencode":      "~/.config/opencode/skills",
    "copilot":       "~/.copilot/skills",
    "qwen-code":     "~/.qwen/skills",
    "trae":          "~/.trae/skills",
    "roo":           "~/.roo/skills",
    "agents-shared": "~/.agents/skills",
}

# 运行数据存在用户目录，不放进技能目录（避免被 git 追踪、被更新覆盖）
STATE_DIR = Path(os.environ.get("SKILL_LIFECYCLE_HOME")
                 or (Path.home() / ".skill-lifecycle"))
STATE_FILE = STATE_DIR / "state.json"

# skill 目录里可能出现的 SKILL 主文件名
SKILL_FILES = ("SKILL.md", "skill.md", "Skill.md")


def parse_frontmatter(text):
    """解析 SKILL.md 开头的 --- 区块，返回 dict。支持 > 和 | 折叠的多行值。"""
    if not text.startswith("---"):
        return {}
    lines = text.splitlines()
    end = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end < 0:
        return {}

    meta = {}
    key = None
    buf = []
    folding = False

    for raw in lines[1:end]:
        stripped = raw.strip()
        # 缩进行 = 上一个键的续行
        if folding and (raw.startswith(" ") or raw.startswith("\t")):
            buf.append(stripped)
            continue
        if ":" not in stripped:
            continue
        k, _, v = stripped.partition(":")
        k = k.strip()
        v = v.strip()
        if key and folding:
            meta[key] = " ".join(buf).strip()
            buf, folding = [], False
        key = k
        if v in (">", "|", ">-", "|-"):
            folding = True
            buf = []
        else:
            meta[k] = v.strip('"').strip("'")
            key, folding = None, False

    if key and folding:
        meta[key] = " ".join(buf).strip()
    return meta


def read_skill(skill_dir):
    """读一个技能目录，返回元信息字典；读不到返回 None。"""
    md = None
    for fn in SKILL_FILES:
        p = skill_dir / fn
        if p.is_file():
            md = p
            break
    if md is None:
        return None

    try:
        text = md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    meta = parse_frontmatter(text)

    # 体积：只算 skill 目录下一层的文件，避免大仓库拖慢扫描
    size = 0
    try:
        for f in md.parent.rglob("*"):
            if f.is_file():
                size += f.stat().st_size
    except OSError:
        pass

    try:
        mtime = time.strftime("%Y-%m-%d", time.localtime(md.stat().st_mtime))
    except OSError:
        mtime = ""

    desc = meta.get("description") or meta.get("description_zh") or ""
    return {
        "name": meta.get("name") or skill_dir.name,
        "dir_name": skill_dir.name,
        "description": desc[:400],
        "license": meta.get("license", ""),
        "author": meta.get("author", ""),
        "size_kb": round(size / 1024, 1),
        "mtime": mtime,
        "has_skill_md": True,
    }


def load_old_state():
    """读旧清单，用于保留使用记录（used / last_used / snoozed）。"""
    if not STATE_FILE.exists():
        return {}
    try:
        old = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    idx = {}
    for s in old.get("skills", []):
        idx[(s.get("platform"), s.get("name"))] = s
    return idx


def scan(verbose=True):
    old = load_old_state()
    skills = []
    platforms = {}

    for plat, raw in PLATFORM_DIRS.items():
        root = Path(raw).expanduser()
        if not root.is_dir():
            continue
        count = 0
        for child in sorted(root.iterdir()):
            if not child.is_dir():
                continue
            info = read_skill(child)
            if info is None:
                continue
            info["platform"] = plat
            info["path"] = str(child)
            # 合并旧的使用记录
            prev = old.get((plat, info["name"]), {})
            info["used"] = prev.get("used", 0)
            info["last_used"] = prev.get("last_used")
            info["snoozed"] = prev.get("snoozed", False)
            skills.append(info)
            count += 1
        platforms[plat] = {"path": str(root), "count": count}

    # 同名跨平台重复检测
    by_name = {}
    for s in skills:
        by_name.setdefault(s["name"], []).append(s["platform"])
    dups = {n: ps for n, ps in by_name.items() if len(ps) > 1}

    state = {
        "version": 1,
        "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "platforms": platforms,
        "total": len(skills),
        "duplicates": dups,
        "skills": skills,
    }

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if verbose:
        print(f"扫描完成：{len(skills)} 个技能，来自 {len(platforms)} 个平台")
        for plat, meta in platforms.items():
            print(f"  {plat:<15} {meta['count']:>3} 个   {meta['path']}")
        if dups:
            print(f"\n跨平台重复 {len(dups)} 组：")
            for n, ps in dups.items():
                print(f"  {n}  ->  {', '.join(ps)}")
        unused = [s for s in skills if s["used"] == 0]
        print(f"\n从没记录过使用的：{len(unused)} 个（首次扫描时全部为 0，属正常）")
        print(f"\n清单已写入：{STATE_FILE}")

    return state


if __name__ == "__main__":
    result = scan(verbose="--json" not in sys.argv)
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
