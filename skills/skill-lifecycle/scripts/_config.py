#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_config.py —— 各脚本共用的路径、阈值和状态语义。

这里放三样东西，避免五个脚本各写一份、慢慢写歪：
  1. 数据目录（state.json / index.json 在哪）
  2. 阈值（多久算陈旧）
  3. 状态语义（disabled / archived / snoozed 分别意味着什么）
"""

import os
from pathlib import Path

# 运行数据目录，可用环境变量覆盖
HOME = Path(os.environ.get("SKILL_LIFECYCLE_HOME")
            or (Path.home() / ".skill-lifecycle"))
STATE_FILE = HOME / "state.json"
INDEX_FILE = HOME / "index.json"

# 多久没更新算陈旧。report 和 update 共用这一个值。
STALE_DAYS = 90

# 描述存多少字。report 的"过长"阈值必须比这个大，否则永远报不出来。
DESC_STORE_LIMIT = 1200
DESC_TOO_LONG = 600


def is_active(skill):
    """停用和归档的技能：不参与检索、不参与覆盖率、不主动推荐。"""
    return not (skill.get("disabled") or skill.get("archived"))


def is_recommendable(skill):
    """能被主动推荐的技能。snoozed 只是"别主动提"，不影响用户手动搜索。"""
    return is_active(skill) and not skill.get("snoozed")


def active_skills(skills):
    return [s for s in skills if is_active(s)]


def recommendable_skills(skills):
    return [s for s in skills if is_recommendable(s)]
