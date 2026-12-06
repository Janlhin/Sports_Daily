#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""体育日刊 · 一键流水线：抓取 -> 渲染 -> 记录日志"""
import glob
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(BASE, "data", "run.log")


def run(script):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    p = subprocess.run([sys.executable, os.path.join(BASE, script)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, cwd=BASE)
    return p.returncode, (p.stdout or "") + (p.stderr or ""), time.time() - t0


def main():
    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"\n===== {stamp} ====="]
    ok = True

    code, out, dur = run("fetch.py")
    lines.append(f"[fetch] exit={code} {dur:.0f}s")
    lines.append(out.strip())

    code2, out2, dur2 = run("render.py")
    lines.append(f"[render] exit={code2} {dur2:.0f}s")
    lines.append(out2.strip())

    if code != 0 or code2 != 0:
        ok = False

    out_dir = os.path.join(BASE, "output")
    dated = sorted(glob.glob(os.path.join(out_dir, "*_Sports_Schedule.html")))
    if not dated:
        ok = False
        lines.append("[check] output/*_Sports_Schedule.html 未生成")
    else:
        lines.append(f"[check] 最新输出 {os.path.basename(dated[-1])}")

    with open(LOG, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    summary = out2.strip().splitlines()[-1] if out2.strip() else ""
    print(summary or "完成")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
