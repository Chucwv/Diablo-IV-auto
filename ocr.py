# -*- coding: utf-8 -*-
"""OCR 兜底：当按名字搜不到时，滚动好友列表逐行识别状态，找在黄门的好友。

需要：pip install pytesseract，并安装 Tesseract-OCR 引擎（含中文 chi_sim 语言包）。
若引擎不在 PATH，取消下面 tesseract_cmd 那行注释并改成你的安装路径。
"""
import time
import cv2
import config as cfg
import control as c

try:
    import pytesseract
    # pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    HAS_OCR = True
except Exception:
    HAS_OCR = False


def _read(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return pytesseract.image_to_string(gray, lang='chi_sim')


def find_friend_on_gold_road(win, max_scrolls=6):
    """返回在黄门的好友行【相对窗口】中心坐标 (x,y)，找不到返回 None。"""
    if not HAS_OCR:
        print("[OCR] 未安装 pytesseract/Tesseract，OCR 兜底不可用")
        return None
    if not cfg.FRIEND_LIST_REGION:
        print("[OCR] 未标定 FRIEND_LIST_REGION，无法滚动识别")
        return None

    rx, ry, rw, rh = cfg.FRIEND_LIST_REGION
    rows = max(1, rh // cfg.FRIEND_ROW_HEIGHT)

    for _ in range(max_scrolls):
        screen = win.grab()
        region = screen[ry:ry + rh, rx:rx + rw]
        for i in range(rows):
            y0 = i * cfg.FRIEND_ROW_HEIGHT
            row = region[y0:y0 + cfg.FRIEND_ROW_HEIGHT, :]
            text = _read(row)
            if any(k in text for k in cfg.GOLD_ROAD_KEYWORDS):
                cx = rx + rw // 2
                cy = ry + y0 + cfg.FRIEND_ROW_HEIGHT // 2
                return (cx, cy)
        # 没找到，鼠标移到列表中间下滚一段
        c.move(*win.to_screen(rx + rw // 2, ry + rh // 2))
        c.scroll(-3)
        time.sleep(0.5)
    return None
