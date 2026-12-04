#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
discover.py —— 扫描各 AI 编程工具的技能目录，生成统一清单 state.json。

只读文件系统，不联网、不上传、不改动任何技能。
只扫每个平台目录的第一层（skills/<name>/SKILL.md），不递归进子目录。

用法：
  python discover.py            扫描并自动重建检索索引
  python discover.py --size     同时精确统计每个技能的体积（慢）
  python discover.py --json     机器可读输出
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _config import HOME, STATE_FILE, DESC_STORE_LIMIT, norm_path  # noqa: E402

# 各平台技能目录（跨平台，用 ~ 展开）
PLATFORM_DIRS = {
    "claude-code":   "~/.claude/skills",
    "codebuddy":     "~/.codebuddy/skills",
    "workbuddy":     "~/.workbuddy/skills",
    "dsh":           "~/.dsh/skills",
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

SKILL_FILES = ("SKILL.md", "skill.md", "Skill.md")

# 重扫时要从旧清单里继承的字段。以后加新状态位，在这里补一行就行。
PERSIST_FIELDS = ("used", "used_30d", "used_source", "last_used", "snoozed",
                  "disabled", "archived", "archived_at")


def parse_frontmatter(text):
    """解析 SKILL.md 开头的 --- 区块。支持 > 和 | 折叠的多行值，兼容 BOM。"""
    text = text.lstrip("\ufeff")          # 记事本存的中文文件常带 BOM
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
    key, buf, folding = None, [], False

    for raw in lines[1:end]:
        stripped = raw.strip()
        if folding and (raw.startswith(" ") or raw.startswith("\t")):
            buf.append(stripped)
            continue
        if ":" not in stripped:
            continue
        k, _, v = stripped.partition(":")
        k, v = k.strip(), v.strip()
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


def read_skill(skill_dir, exact_size=False):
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

    # 体积：默认只算 SKILL.md，不递归。递归几 MB 的资产目录会把扫描拖到秒级。
    try:
        size = md.stat().st_size
        if exact_size:
            size = sum(f.stat().st_size for f in md.parent.rglob("*") if f.is_file())
    except OSError:
        size = 0

    try:
        mtime = time.strftime("%Y-%m-%d", time.localtime(md.stat().st_mtime))
    except OSError:
        mtime = ""

    return {
        "name": meta.get("name") or skill_dir.name,
        "dir_name": skill_dir.name,
        "description": (meta.get("description") or "")[:DESC_STORE_LIMIT],
        "description_zh": (meta.get("description_zh") or "")[:DESC_STORE_LIMIT],
        "license": meta.get("license", ""),
        "author": meta.get("author", ""),
        "version": meta.get("version", ""),
        "size_kb": round(size / 1024, 1),
        "mtime": mtime,
        "has_skill_md": True,
    }


def load_old_state():
    """按技能目录的完整路径做键。同名不同目录是两个独立记录。"""
    if not STATE_FILE.exists():
        return {}
    try:
        old = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {norm_path(s["path"]): s
            for s in old.get("skills", []) if s.get("path")}


def scan(verbose=True, exact_size=False):
    t0 = time.time()
    old = load_old_state()
    skills, platforms = [], {}

    for plat, raw in PLATFORM_DIRS.items():
        root = Path(raw).expanduser()
        if not root.is_dir():
            continue
        count = 0
        for child in sorted(root.iterdir()):
            if not child.is_dir():
                continue
            info = read_skill(child, exact_size)
            if info is None:
                continue
            info["platform"] = plat
            info["path"] = str(child)

            # 继承旧记录的全部状态位，别只捡几个
            prev = old.get(norm_path(child), {})
            for k in PERSIST_FIELDS:
                if k in prev:
                    info[k] = prev[k]
            info.setdefault("used", 0)
            # 没继承到来源就明确标 none（"没有数据"），
            # 不能让下游把 None 当成"用过"或"没用过"
            info.setdefault("used_source", "none")
            # 目录既然扫到了，之前标记的缺失就该清掉
            info["missing"] = False
            info.pop("missing_since", None)
            skills.append(info)
            count += 1
        platforms[plat] = {"path": str(root), "count": count}

    # 重名检测：同名但不同目录。区分「同平台重复」和「跨平台重复」
    by_name = {}
    for s in skills:
        by_name.setdefault(s["name"], []).append(s)
    dup_same, dup_cross = {}, {}
    for n, items in by_name.items():
        if len(items) < 2:
            continue
        plats = [i["platform"] for i in items]
        if len(set(plats)) < len(plats):
            dup_same[n] = [{"platform": i["platform"], "path": i["path"]}
                           for i in items]
        else:
            dup_cross[n] = plats

    # 旧清单里有、这次没扫到的技能：保留记录并标记 missing，别静默丢弃
    seen = {norm_path(s["path"]) for s in skills if s.get("path")}
    missing = []
    for key, prev in old.items():
        if key in seen:
            continue
        rec = {k: prev.get(k) for k in PERSIST_FIELDS}
        for k in ("name", "platform", "path", "description", "description_zh"):
            rec[k] = prev.get(k)
        rec["missing"] = True
        rec["missing_since"] = prev.get("missing_since") or time.strftime("%Y-%m-%d")
        skills.append(rec)
        missing.append(rec)

    state = {
        "version": 2,
        "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "scan_ms": int((time.time() - t0) * 1000),
        "platforms": platforms,
        "total": len(skills),
        "duplicates": {"same_platform": dup_same, "cross_platform": dup_cross},
        "skills": skills,
    }

    HOME.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                          encoding="utf-8")

    # 扫完顺手重建索引，省得用户忘了 build 导致搜不到新技能
    index_note = ""
    try:
        import search
        n = search.build(quiet=True)
        index_note = f"，索引已重建（{n} 个）"
    except Exception as e:                      # 索引失败不该影响扫描结果
        index_note = f"，索引重建失败：{e}"

    if verbose:
        print(f"扫描完成：{len(skills)} 个技能，来自 {len(platforms)} 个平台，"
              f"耗时 {state['scan_ms']} ms{index_note}")
        for plat, meta in platforms.items():
            print(f"  {plat:<15} {meta['count']:>3} 个   {meta['path']}")
        if dup_cross:
            print(f"\n跨平台重复 {len(dup_cross)} 组（同名装在不同工具里）：")
            for n, ps in dup_cross.items():
                print(f"  {n}  ->  {', '.join(ps)}")
        if dup_same:
            print(f"\n同平台重复 {len(dup_same)} 组（同一工具里同一个名字出现多次）：")
            for n, items in dup_same.items():
                print(f"  {n}")
                for i in items:
                    print(f"     {i['path']}")
        unused = [s for s in skills if s.get("used", 0) == 0]
        print(f"\n从没记录过使用的：{len(unused)} 个（首次扫描时全部为 0，属正常）")
        if missing:
            print(f"\n注意：{len(missing)} 个技能目录找不到了，记录已保留并标记 missing")
            for m in missing[:5]:
                print(f"  {m['name']} ({m['platform']})")
        print(f"清单已写入：{STATE_FILE}")

    return state


if __name__ == "__main__":
    result = scan(verbose="--json" not in sys.argv,
                  exact_size="--size" in sys.argv)
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
