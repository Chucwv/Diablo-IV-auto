# -*- coding: utf-8 -*-
"""主循环：蹭车进黄门 -> （刷图） -> 重复。

以管理员身份运行。鼠标甩到屏幕左上角可急停（pydirectinput FAILSAFE）。
"""
import time
from window import GameWindow
from party import join_gold_road


def farm_map(win):
    """TODO: 你的刷图逻辑（清怪 / 捡装备 / 找出口）。先留空。"""
    print("[farm] 刷图逻辑待实现……")
    time.sleep(3)


def run():
    win = GameWindow()
    win.locate()
    win.focus()
    time.sleep(0.5)

    print("3 秒后开始。急停：鼠标甩到屏幕左上角。")
    time.sleep(3)

    rounds = 0
    while True:
        ok = join_gold_road(win)
        if not ok:
            print("进图失败，停止。检查模板/坐标标定。")
            break
        rounds += 1
        print(f"=== 第 {rounds} 次进图成功 ===")

        farm_map(win)

        # TODO: 刷完后回城/重置，再进入下一轮蹭车
        print("（先只跑通进图流程，调好后去掉下面的 break 接刷图循环）")
        break


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("\n已手动中断")
