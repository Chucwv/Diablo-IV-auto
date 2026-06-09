# -*- coding: utf-8 -*-
"""验证脚本：测试脚本复刻的“移动+攻击”能不能让角色动起来。

复刻自 鼠标宏.png：按住右键(朝光标移动+普攻) + 依次放技能 4,2,1,3。
右键和数字键是游戏直接输入，pydirectinput 能发进去（不依赖那个硬件中键宏）。

以管理员身份运行：python test_macro.py
进游戏，站在空旷能走动处，运行后 3 秒内别碰鼠标。
"""
import time
from window import GameWindow
import control


def main():
    win = GameWindow()
    win.locate()
    win.focus()
    time.sleep(0.5)
    print("3 秒后：朝右移动+放技能2秒，再朝左2秒。看角色有没有走动+放技能。")
    time.sleep(3)

    print("→ 朝右(0°) 移动+攻击 2 秒")
    control.move_attack(win, angle_deg=0, duration=2.0)
    time.sleep(0.6)

    print("→ 朝左(180°) 移动+攻击 2 秒")
    control.move_attack(win, angle_deg=180, duration=2.0)
    time.sleep(0.6)

    print("→ 原地放一轮技能")
    control.cast_skills()

    print("\n完成。判断：")
    print("  角色走动并放技能了 -> 成功！可以开做自动导航 navigate.py")
    print("  只放技能不走       -> 右键不是“移动”，告诉我右键在游戏里是什么")
    print("  完全没反应         -> 数字键/右键键位对不上，把你的技能键位告诉我")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已中断")
