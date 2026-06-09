# -*- coding: utf-8 -*-
"""游戏窗口定位与截图。所有识别都在窗口内进行，点击坐标换算成屏幕绝对坐标。"""
import time
import numpy as np
import cv2
import mss
import pygetwindow as gw
from config import WINDOW_TITLE


class GameWindow:
    def __init__(self, title=WINDOW_TITLE):
        self.title = title
        self._sct = mss.mss()
        self.rect = None  # (left, top, width, height) 窗口外框

    def locate(self):
        """找到游戏窗口，记录其屏幕位置和尺寸。"""
        wins = [w for w in gw.getWindowsWithTitle(self.title)
                if self.title in (w.title or "")]
        if not wins:
            raise RuntimeError(f"找不到游戏窗口：{self.title}（游戏开了吗？标题对不对？）")
        w = wins[0]
        if w.isMinimized:
            w.restore()
            time.sleep(0.3)
        self.rect = (w.left, w.top, w.width, w.height)
        return self.rect

    def focus(self):
        """把游戏窗口切到前台（截图和输入都要求游戏在前台）。"""
        wins = [w for w in gw.getWindowsWithTitle(self.title)
                if self.title in (w.title or "")]
        if wins:
            try:
                wins[0].activate()
            except Exception:
                pass

    def grab(self):
        """截取整个游戏窗口，返回 BGR 图。"""
        if self.rect is None:
            self.locate()
        l, t, wd, ht = self.rect
        img = np.array(self._sct.grab({"left": l, "top": t, "width": wd, "height": ht}))
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    def to_screen(self, x, y):
        """窗口相对坐标 -> 屏幕绝对坐标。"""
        if self.rect is None:
            self.locate()
        l, t, _, _ = self.rect
        return (int(l + x), int(t + y))
