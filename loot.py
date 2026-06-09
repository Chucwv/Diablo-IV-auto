# -*- coding: utf-8 -*-
"""掉落识别 + 左键拾取。

原理：掉落标签是深色背景上的彩色文字。按颜色（紫符文/黄金币/青棱柱/白材料）
找出文字块，左键点击去捡。避开火焰背景(红橙)和 UI 区域，并排除队友名字。
不用给每种掉落做模板。
"""
import os
import re
import glob
import time
import random
import cv2
import numpy as np

import state
import control as c
import vision as v
import config as cfg


def _imread_unicode(path):
    """支持中文路径读图。"""
    data = np.fromfile(path, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


_avoid_cache = None
_must_cache = None

# ---------------- OCR：读标签文字 ----------------
_OCR_READY = None
_pt = None
_CJK = re.compile(r"[一-鿿]")


def _ocr_init():
    global _OCR_READY, _pt
    if _OCR_READY is None:
        _OCR_READY = False
        if cfg.OCR_ENABLE:
            try:
                import pytesseract
                os.environ["TESSDATA_PREFIX"] = os.path.abspath(cfg.TESSDATA_DIR)
                pytesseract.pytesseract.tesseract_cmd = cfg.TESSERACT_EXE
                _pt = pytesseract
                _OCR_READY = os.path.exists(cfg.TESSERACT_EXE)
                if not _OCR_READY:
                    print("[ocr] 找不到 tesseract.exe，OCR 关闭（退回纯颜色识别）")
            except Exception as e:
                print(f"[ocr] 初始化失败，OCR 关闭：{e}")
                _OCR_READY = False
    return _OCR_READY


def _ocr_name(crop_bgr):
    """对原图标签裁片 OCR，返回识别到的中文名。
    用灰度+Otsu(反相为黑字白底)+放大，对“亮文字/暗背景”的游戏标签效果最好。"""
    if crop_bgr is None or crop_bgr.size == 0:
        return ""
    g = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    g = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    g = cv2.copyMakeBorder(g, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    try:
        txt = _pt.image_to_string(g, lang="chi_sim", config="--psm 7")
    except Exception:
        return ""
    return "".join(_CJK.findall(txt))


def _must_templates():
    """加载必捡材料模板（must*.png），缓存。"""
    global _must_cache
    if _must_cache is None:
        _must_cache = []
        for p in sorted(glob.glob(cfg.MUST_GLOB)):
            t = _imread_unicode(p)
            if t is not None:
                _must_cache.append(t)
    return _must_cache


def detect_must(win):
    """识别必捡材料，返回中心坐标列表（窗口相对），按离屏幕中心由近到远排序。"""
    tpls = _must_templates()
    if not tpls:
        return []
    img = win.grab()
    H, W = img.shape[:2]
    found = []
    for tpl in tpls:
        h, w = tpl.shape[:2]
        if h > H or w > W:
            continue
        res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.where(res >= cfg.MUST_THRESHOLD)
        found += [(int(x + w // 2), int(y + h // 2)) for x, y in zip(xs, ys)]
    if cfg.LOOT_REGION:
        rx, ry, rw, rh = cfg.LOOT_REGION
        found = [(x, y) for (x, y) in found if rx <= x <= rx + rw and ry <= y <= ry + rh]
    dedup = []
    for p in found:
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= 25 ** 2 for q in dedup):
            dedup.append(p)
    cx, cy = W / 2.0, H / 2.0
    dedup.sort(key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
    return dedup


def _avoid_templates():
    """加载 avoid/ 里所有要避开的标签模板（缓存）。"""
    global _avoid_cache
    if _avoid_cache is None:
        _avoid_cache = []
        d = cfg.AVOID_DIR
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.lower().endswith((".png", ".jpg", ".bmp")):
                    t = _imread_unicode(os.path.join(d, f))
                    if t is not None:
                        _avoid_cache.append((f, t))
    return _avoid_cache


def _avoid_boxes(img):
    """avoid 标签在画面上的位置（用于排除不捡）。"""
    boxes = []
    for _, tpl in _avoid_templates():
        res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.where(res >= cfg.AVOID_THRESHOLD)
        h, w = tpl.shape[:2]
        for x, y in zip(xs, ys):
            boxes.append((int(x), int(y), w, h))
    return boxes


def _color_mask(hsv):
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    purple = (h >= 120) & (h <= 150) & (s > 70) & (v > 90)
    gold = (h >= 28) & (h <= 63) & (s > 80) & (v > 110)  # 金黄(首领战利品/腐化根藤)+黄(金币)
    orange = (h <= 24) & (s > 110) & (v > 120)           # 橙色标签(散光棱柱等)；靠密度+OCR滤岩浆
    cyan = (h >= 85) & (h <= 112) & (s > 70) & (v > 110)
    white = (s < 55) & (v > 185)
    return (purple | gold | orange | cyan | white).astype(np.uint8) * 255


def _block_ui(mask, W, H):
    for (x0, y0, x1, y1) in cfg.LOOT_BLOCK_ZONES:
        mask[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = 0


def _name_boxes(img):
    """队友名字的位置（用于排除）。无模板则返回空。"""
    p = cfg.LOOT_NAME_TEMPLATE
    if not os.path.exists(p):
        return []
    tpl = _imread_unicode(p)
    if tpl is None:
        return []
    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    th = max(0.6, cfg.THRESHOLD - 0.08)
    ys, xs = np.where(res >= th)
    h, w = tpl.shape[:2]
    return [(int(x), int(y), w, h) for x, y in zip(xs, ys)]


def _overlap(b, boxes, margin=6):
    bx, by, bw, bh = b
    for (x, y, w, h) in boxes:
        if (bx < x + w + margin and bx + bw + margin > x and
                by < y + h + margin and by + bh + margin > y):
            return True
    return False


def detect_labels(win):
    """返回掉落标签中心坐标列表（窗口相对），已排除 UI 与队友名。"""
    img = win.grab()
    H, W = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = _color_mask(hsv)
    if cfg.LOOT_REGION:
        # 只在框定区域内识别，区域外全部清零（避免点到状态栏等 UI）
        rx, ry, rw, rh = cfg.LOOT_REGION
        keep = np.zeros_like(mask)
        ry2, rx2 = min(H, ry + rh), min(W, rx + rw)
        ry0, rx0 = max(0, ry), max(0, rx)
        keep[ry0:ry2, rx0:rx2] = mask[ry0:ry2, rx0:rx2]
        mask = keep
    else:
        _block_ui(mask, W, H)

    k = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 3))
    m = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    exclude = _name_boxes(img) + _avoid_boxes(img)
    hmin, hmax = cfg.LOOT_BOX_H
    wmin, wmax = cfg.LOOT_BOX_W
    dmin, dmax = cfg.LOOT_TEXT_DENSITY
    use_ocr = _ocr_init()
    items = []   # (cx, cy, name)
    for cnt in cnts:
        x, y, bw, bh = cv2.boundingRect(cnt)
        if not (hmin <= bh <= hmax and wmin <= bw <= wmax):
            continue
        if bw / bh < 1.3 or cv2.contourArea(cnt) < 120:
            continue
        # 用合并前的 mask 算框内颜色密度：文字稀疏=保留，岩浆实心=滤掉
        roi = mask[y:y + bh, x:x + bw]
        if roi.size == 0:
            continue
        density = float((roi > 0).mean())
        if not (dmin <= density <= dmax):
            continue
        if _overlap((x, y, bw, bh), exclude, margin=cfg.AVOID_MARGIN):
            continue  # 排除队友名字 / 不捡的掉落
        name = ""
        if use_ocr:
            pad = 3
            crop = img[max(0, y - pad):y + bh + pad, max(0, x - pad):x + bw + pad]
            name = _ocr_name(crop)
            if cfg.OCR_REQUIRE_NAME and len(name) < cfg.OCR_MIN_CJK:
                continue  # 没读出名字 = 不是真标签，跳过不点
            if name and any(kw in name for kw in cfg.AVOID_NAME_KEYWORDS):
                continue  # 名字含排除关键词（如“符印”），不捡
        items.append((x + bw // 2, y + bh // 2, name))
    return items, (W, H)


def pickup_loot(win, min_time=0):
    """逐个点击掉落标签拾取，由近及远。
    至少持续 min_time 秒（期间没东西就等一下再扫，给掉落飞出/角色走过去的时间），
    满足最短时间且确实没掉落后才结束；最多点击 LOOT_MAX_CLICKS 次。"""
    print(f"[loot] 颜色识别拾取掉落（至少 {min_time:.0f} 秒）")
    start = time.time()
    clicked = 0
    while True:
        state.check()
        # 最高优先级：必捡材料，先捡它
        must = detect_must(win)
        if must:
            c.click(*win.to_screen(*must[0]))
            clicked += 1
            if clicked >= cfg.LOOT_MAX_CLICKS and time.time() - start >= min_time:
                break
            time.sleep(random.uniform(*cfg.LOOT_CLICK_GAP))
            continue
        items, (W, H) = detect_labels(win)
        if items:
            cx, cy = W / 2.0, H / 2.0
            bx, by, name = min(items, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
            print(f"[loot] 捡: {name or '(未读出名字)'}")
            c.click(*win.to_screen(bx, by))   # 左键点击拾取
            clicked += 1
            if clicked >= cfg.LOOT_MAX_CLICKS and time.time() - start >= min_time:
                break
            time.sleep(random.uniform(*cfg.LOOT_CLICK_GAP))
        else:
            # 没检测到文字就不点；若还没到最短时间，等一下再扫
            if time.time() - start >= min_time:
                break
            time.sleep(0.5)
    print(f"[loot] 点击拾取 {clicked} 次，用时 {time.time() - start:.0f} 秒")
    return clicked


def manage_inventory(win):
    """按 C 开背包 -> 右键所有 pack 物品（pack1/pack2… 两种都用）-> Esc 关闭。"""
    print("[inv] 打开背包整理")
    c.key(cfg.INVENTORY_KEY)
    time.sleep(0.8)
    templates = sorted(glob.glob(cfg.PACK_GLOB))
    if not templates:
        print("[inv] 没有 pack 模板，跳过整理")
        c.key("esc")
        time.sleep(0.5)
        return 0
    total = 0
    for _ in range(cfg.PACK_PASSES):
        state.check()
        screen = win.grab()
        matches = []
        for tp in templates:
            try:
                matches += v.find_all(win, tp, threshold=cfg.PACK_THRESHOLD, screen=screen)
            except FileNotFoundError:
                pass
        # 去重相近点（两种模板可能匹配到同一物品附近）
        dedup = []
        for (x, y) in matches:
            if all((x - qx) ** 2 + (y - qy) ** 2 >= 20 ** 2 for qx, qy in dedup):
                dedup.append((x, y))
        if not dedup:
            break
        for (x, y) in dedup:
            state.check()
            c.click(*win.to_screen(x, y), button="right")  # 右键用掉
            total += 1
            time.sleep(random.uniform(*cfg.PACK_CLICK_GAP))
    c.key("esc")
    time.sleep(0.5)
    print(f"[inv] 右键处理 {total} 个物品，已关背包")
    return total
