#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
backup.py —— 技能清单的备份与迁移。换电脑、重装系统时用。

用法：
  python backup.py export                     导出清单（只含记录，不含技能文件）
  python backup.py export --with-files        连技能目录一起打包（可能很大）
  python backup.py export --out D:/bak.zip    指定输出路径
  python backup.py import bak.zip             恢复清单
  python backup.py import bak.zip --dry-run   只看会恢复什么，不写盘

默认只导出 state.json：清单 + 使用记录 + 状态位，通常几十 KB。
技能文件本身不在里面 —— 恢复后用 npx skills add 或手动复制补回来。
"""

import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HOME = Path(os.environ.get("SKILL_LIFECYCLE_HOME")
            or (Path.home() / ".skill-lifecycle"))
STATE_FILE = HOME / "state.json"


def do_export(out=None, with_files=False):
    if not STATE_FILE.exists():
        print("还没有技能清单，先运行 discover.py")
        sys.exit(1)

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if not out:
        stamp = time.strftime("%Y%m%d-%H%M")
        out = str(Path.home() / f"skills-backup-{stamp}.zip")

    manifest = {
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total": state.get("total", 0),
        "platforms": state.get("platforms", {}),
        "skills": [
            {k: s.get(k) for k in
             ("name", "platform", "path", "description", "used", "last_used",
              "snoozed", "disabled", "archived")}
            for s in state.get("skills", [])
        ],
    }

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("state.json", json.dumps(state, ensure_ascii=False, indent=2))
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

        if with_files:
            added = 0
            for s in state.get("skills", []):
                src = Path(s.get("path", ""))
                if not src.is_dir():
                    continue
                for f in src.rglob("*"):
                    if f.is_file():
                        arc = f"files/{s['platform']}/{s['name']}/{f.relative_to(src)}"
                        try:
                            z.write(f, arc)
                            added += 1
                        except OSError:
                            pass
            print(f"已打包 {added} 个技能文件")

    size_kb = Path(out).stat().st_size / 1024
    print(f"导出完成：{out}  ({size_kb:.1f} KB)")
    if not with_files:
        print("只含清单和记录。技能文件没打包，恢复后需重新安装。")
        print("要连文件一起打包，加 --with-files")


def do_import(src, dry_run=False):
    src = Path(src)
    if not src.exists():
        print(f"文件不存在：{src}")
        sys.exit(1)

    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        if "state.json" not in names:
            print("这不是本工具导出的备份包（缺少 state.json）")
            sys.exit(1)
        state = json.loads(z.read("state.json").decode("utf-8"))

    skills = state.get("skills", [])
    missing = [s for s in skills if not Path(s.get("path", "")).is_dir()]

    print(f"备份包含 {len(skills)} 个技能的记录，导出时间 {state.get('scanned_at', '未知')}")
    print(f"其中 {len(missing)} 个在当前机器上找不到目录（需要重新安装）")

    if dry_run:
        if missing:
            print("\n缺失清单：")
            for s in missing[:20]:
                print(f"  {s['name']} ({s['platform']})")
        print("\n这是预演，没有写任何文件。")
        return

    HOME.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        bak = STATE_FILE.with_suffix(f".json.bak-{time.strftime('%Y%m%d%H%M%S')}")
        shutil.copy2(STATE_FILE, bak)
        print(f"旧清单已备份到：{bak}")

    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    print(f"已恢复到：{STATE_FILE}")
    if missing:
        print("提示：缺失的技能目录下次 discover.py 扫描时会被剔除。")


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        sys.exit(1)

    cmd = argv[0]
    if cmd == "export":
        out = None
        if "--out" in argv:
            i = argv.index("--out")
            if i + 1 < len(argv):
                out = argv[i + 1]
        do_export(out, "--with-files" in argv)
    elif cmd == "import":
        rest = [a for a in argv[1:] if not a.startswith("--")]
        if not rest:
            print("用法: python backup.py import <备份.zip> [--dry-run]")
            sys.exit(1)
        do_import(rest[0], "--dry-run" in argv)
    else:
        print(f"不认识的命令：{cmd}")
        print("可用：export、import")
        sys.exit(1)


if __name__ == "__main__":
    main()
