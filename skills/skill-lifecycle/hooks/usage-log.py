#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
usage-log.py —— PostToolUse hook：每次技能被调用，往 usage.log 追加一行。

这是"真实使用数据"的唯一来源。没有它，used 就只是手动记账，永远是 0。

挂载方式见 references/collect.md。核心要求：任何异常都必须静默退出，
绝不能因为日志写失败而阻塞用户正在做的事。
"""

import json
import os
import sys
import time
from pathlib import Path

HOME = Path(os.environ.get("SKILL_LIFECYCLE_HOME")
            or (Path.home() / ".skill-lifecycle"))
LOG = HOME / "usage.log"

# 各平台给"加载技能"这个工具的命名不完全一样，宽松匹配
SKILL_TOOLS = ("skill", "skills", "load_skill", "use_skill", "invoke_skill")


def main():
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return
        data = json.loads(raw)
    except Exception:
        return

    tool = (data.get("tool_name") or "").strip()
    if tool.lower() not in SKILL_TOOLS:
        return

    ti = data.get("tool_input") or {}
    name = ""
    for key in ("skill", "name", "skill_name", "command"):
        v = ti.get(key)
        if isinstance(v, str) and v.strip():
            name = v.strip()
            break
    if not name:
        return

    # 去掉可能带的路径或参数，只留技能名
    name = name.replace("\\", "/").rstrip("/").split("/")[-1]

    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "skill": name,
        "session": data.get("session_id") or "",
        "cwd": data.get("cwd") or "",
        "platform": os.environ.get("SKILL_LIFECYCLE_PLATFORM") or "",
    }

    try:
        HOME.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    main()
    # PostToolUse 不需要返回值；显式输出空对象防止宿主等待
    try:
        sys.stdout.write('{"continue": true}')
    except Exception:
        pass
