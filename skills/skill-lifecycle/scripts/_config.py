#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
_config.py —— 各脚本共用的路径、阈值和状态语义。

这里放三样东西，避免五个脚本各写一份、慢慢写歪：
  1. 数据目录（state.json / index.json 在哪）
  2. 阈值（多久算陈旧、描述多长算过长）
  3. 状态语义（missing / disabled / archived / snoozed 分别意味着什么）

唯一标识用「技能目录的完整路径」，不用名字。
原因：同一个平台目录下可能装了两个 name 相同、目录名不同的技能，
用名字做键会把它们合并成一条，管理时还会一次改两份。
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


def norm_path(p):
    """唯一键用的路径规范化：Windows 转小写并统一分隔符，其余平台原样。"""
    return os.path.normcase(str(Path(p)))


def is_present(skill):
    """目录还在磁盘上。缺失的记录保留下来，是为了让用户知道曾经装过什么。"""
    return not skill.get("missing")


def is_active(skill):
    """参与检索、覆盖率和主动推荐：目录在、没停用、没归档。"""
    if skill.get("missing"):
        return False
    return not (skill.get("disabled") or skill.get("archived"))


def is_recommendable(skill):
    """能被主动推荐。snoozed 只是"别主动提"，不影响用户手动搜索。"""
    return is_active(skill) and not skill.get("snoozed")


def active_skills(skills):
    return [s for s in skills if is_active(s)]


def recommendable_skills(skills):
    return [s for s in skills if is_recommendable(s)]
