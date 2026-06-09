# -*- coding: utf-8 -*-
"""剪裁录制轨迹：删掉末尾的 N 秒（比如录制时多走了几步）。

用法：
  python trim_path.py path1 2.0      # 把 path1 末尾 2 秒删掉
  python trim_path.py path1 3.5      # 改成删 3.5 秒（每次都从 .bak 原件剪，可反复调）

每个文件第一次运行会自动备份成 *.json.bak，之后都从该备份剪，所以反复试不同秒数不会累积。
"""
import sys
import os
import json


def main():
    if len(sys.argv) < 3:
        print("用法: python trim_path.py <名字(如path1)> <删掉末尾秒数>")
        return
    name = sys.argv[1].replace(".json", "")
    cut = float(sys.argv[2])
    path = os.path.join("paths", name + ".json")
    bak = path + ".bak"

    if not os.path.exists(bak):
        import shutil
        shutil.copy(path, bak)
        print(f"已备份原件 -> {bak}")

    events = json.load(open(bak, encoding="utf-8"))
    t_end = events[-1][0]
    keep_until = t_end - cut
    trimmed = [e for e in events if e[0] <= keep_until]
    if not trimmed:
        print("剪太多了，全没了，取消")
        return
    json.dump(trimmed, open(path, "w", encoding="utf-8"), ensure_ascii=False)

    last = trimmed[-1]
    moves = [e for e in trimmed if e[1] == "move"]
    print(f"原 {len(events)} 事件 / {t_end:.1f}秒  ->  剪后 {len(trimmed)} 事件 / {trimmed[-1][0]:.1f}秒")
    if moves:
        print(f"新结尾光标位置: x={moves[-1][2]} y={moves[-1][3]}")
    print(f"已写入 {path}（原件留在 {bak}，想改秒数就再跑一次）")


if __name__ == "__main__":
    main()
