# -*- coding: utf-8 -*-
"""标定工具：裁模板 + 记录坐标。

用法（以管理员身份运行）：
  1. 进游戏，切到要标定的画面
  2. 运行本脚本
  3. F8 = 截当前整窗口存到 captures/（用画图等工具从中裁出小图，存到 templates/）
     F9 = 把鼠标停在某个按钮上按 F9，打印该点【相对窗口】坐标，填进 config.COORDS
     F10 = 退出
"""
import os
import ctypes
import ctypes.wintypes
import datetime
import cv2
import keyboard
from window import GameWindow

os.makedirs("captures", exist_ok=True)


def cursor_pos():
    pt = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def main():
    win = GameWindow()
    win.locate()
    l, t, w, h = win.rect
    print(f"游戏窗口：left={l} top={t} 尺寸={w}x{h}")
    print("F8=截全窗口   F9=记录鼠标相对坐标   F10=退出")

    def shot():
        img = win.grab()
        name = f"captures/shot_{datetime.datetime.now():%H%M%S}.png"
        cv2.imwrite(name, img)
        print("已保存", name)

    def record():
        x, y = cursor_pos()
        print(f"  相对窗口坐标 = ({x - l}, {y - t})   屏幕坐标 = ({x}, {y})")

    keyboard.add_hotkey('f8', shot)
    keyboard.add_hotkey('f9', record)
    keyboard.wait('f10')
    print("退出")


if __name__ == "__main__":
    main()
