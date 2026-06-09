# -*- coding: utf-8 -*-
"""诊断：回放为什么不走路。分两步隔离原因。

以管理员身份运行：python test_replay.py
蹭车进图、站出生点后运行，3 秒内别碰鼠标。
"""
import time
import json
from window import GameWindow
import control
import config as cfg


def main():
    win = GameWindow()
    win.locate()
    win.focus()
    time.sleep(0.5)
    path = json.load(open("paths/path1.json", encoding="utf-8"))
    print(f"轨迹 path1：{len(path)} 点 / {path[-1][0]:.1f} 秒")

    print("\n3 秒后【测试A：纯走路，不放技能】——看角色会不会按轨迹走")
    time.sleep(3)
    control.replay_path(win, path, time_scale=1.0, jitter=0, cast_skills=False)

    print("\n判断：")
    print("  角色走了      -> 右键走路没问题，之前不走是【技能定身】。把 REPLAY_SKILL_INTERVAL 调大或 REPLAY_CAST_SKILLS=False")
    print("  还是不走      -> 是右键/坐标问题。告诉我：游戏里“右键”是不是设成了“移动”？录制和现在窗口大小/位置一样吗？")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已中断")
