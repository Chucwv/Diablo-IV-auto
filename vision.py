# -*- coding: utf-8 -*-
"""窗口内模板匹配。"""
import os
import time
import cv2
import numpy as np

_cache = {}


def load(path):
    if path not in _cache:
        # 用 imdecode 支持中文/含空格路径（cv2.imread 读不了非 ASCII 路径）
        if not os.path.exists(path):
            raise FileNotFoundError(f"模板读不到：{path}（裁好放进 templates/ 了吗？）")
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(f"模板无法解码：{path}")
        _cache[path] = img
    return _cache[path]


def size(template_path):
    """返回模板的 (宽, 高)，用于在命中中心附近随机落点。"""
    tpl = load(template_path)
    h, w = tpl.shape[:2]
    return (w, h)


def find(win, template_path, threshold=0.8, screen=None):
    """在窗口里找模板，返回相对窗口的中心坐标 (x,y)，找不到返回 None。"""
    if screen is None:
        screen = win.grab()
    tpl = load(template_path)
    res = cv2.matchTemplate(screen, tpl, cv2.TM_CCOEFF_NORMED)
    _, maxv, _, maxloc = cv2.minMaxLoc(res)
    if maxv < threshold:
        return None
    h, w = tpl.shape[:2]
    return (maxloc[0] + w // 2, maxloc[1] + h // 2)


def find_all(win, template_path, threshold=0.85, screen=None, min_dist=20):
    """找出模板的所有匹配，返回去重后的中心坐标列表（窗口相对）。"""
    if screen is None:
        screen = win.grab()
    tpl = load(template_path)
    res = cv2.matchTemplate(screen, tpl, cv2.TM_CCOEFF_NORMED)
    h, w = tpl.shape[:2]
    ys, xs = np.where(res >= threshold)
    pts = sorted(zip(xs, ys), key=lambda p: -res[p[1], p[0]])
    kept = []
    for (x, y) in pts:
        cx, cy = x + w // 2, y + h // 2
        if all((cx - kx) ** 2 + (cy - ky) ** 2 >= min_dist ** 2 for kx, ky in kept):
            kept.append((cx, cy))
    return kept


def wait_for(win, template_path, timeout=10, threshold=0.8, interval=0.4):
    """轮询等待模板出现，返回坐标或 None。"""
    end = time.time() + timeout
    while time.time() < end:
        pt = find(win, template_path, threshold)
        if pt:
            return pt
        time.sleep(interval)
    return None
