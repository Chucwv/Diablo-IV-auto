# -*- coding: utf-8 -*-
"""键鼠模拟（DirectInput）+ 剪贴板粘贴 + 拟人化随机。

注意：暗黑4是 DirectX 游戏，必须用 pydirectinput，普通 pyautogui 进不去。
脚本需【以管理员身份运行】，否则输入打不进游戏。
"""
import time
import math
import random
import ctypes
import ctypes.wintypes
import pydirectinput
import pyperclip
import state
from config import (CLICK_DELAY, MOVE_DELAY, ACTION_GAP, CLICK_PADDING,
                    MOVE_DURATION, MOVE_CURVE, TEMPLATE_CLICK_SPREAD,
                    MOVE_BUTTON, SKILL_KEYS, SKILL_PRESS, STEER_RADIUS)

pydirectinput.PAUSE = 0.0          # 自己控制停顿
pydirectinput.FAILSAFE = True      # 鼠标甩到屏幕左上角 -> 抛异常急停


def rnd(rng):
    return random.uniform(*rng)


def sleep_action():
    """大步骤之间的随机停顿。"""
    time.sleep(rnd(ACTION_GAP))


def _resolve_point(target):
    """target 可以是 (x,y) 单点，或 (x,y,w,h) 矩形。
    矩形则在内部随机取一点（边缘留 CLICK_PADDING），返回 (x,y)。"""
    if target is None:
        raise ValueError("点击目标为空（坐标没标定？）")
    if len(target) == 2:
        return int(target[0]), int(target[1])
    x, y, w, h = target
    p = CLICK_PADDING
    rx = random.randint(int(x + p), int(x + w - p))
    ry = random.randint(int(y + p), int(y + h - p))
    return rx, ry


def get_cursor_pos():
    pt = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _bezier(t, p0, p1, p2, p3):
    """三次贝塞尔曲线在参数 t 处的点。"""
    u = 1 - t
    x = (u ** 3) * p0[0] + 3 * (u ** 2) * t * p1[0] + 3 * u * (t ** 2) * p2[0] + (t ** 3) * p3[0]
    y = (u ** 3) * p0[1] + 3 * (u ** 2) * t * p1[1] + 3 * u * (t ** 2) * p2[1] + (t ** 3) * p3[1]
    return x, y


def _ease(t):
    """缓入缓出（smoothstep），让起步和收尾减速，中段加速。"""
    return t * t * (3 - 2 * t)


def move(x, y, duration=None):
    """沿随机弧度的三次贝塞尔曲线、带加减速地把鼠标移到 (x, y)。"""
    state.check()
    x, y = int(x), int(y)
    start = get_cursor_pos()
    dist = math.hypot(x - start[0], y - start[1])

    # 距离极近就直接到位，不画曲线
    if dist < 4:
        pydirectinput.moveTo(x, y)
        time.sleep(rnd(MOVE_DELAY))
        return

    # 整段耗时随距离在区间内取值
    if duration is None:
        lo, hi = MOVE_DURATION
        duration = max(lo, min(hi, lo + (hi - lo) * (dist / 1400.0)))

    # 两个控制点落在直线附近、向随机一侧偏移，形成自然弧度
    offset = min(140.0, dist * MOVE_CURVE)

    def _ctrl(frac):
        bx = start[0] + (x - start[0]) * frac
        by = start[1] + (y - start[1]) * frac
        return (bx + random.uniform(-offset, offset),
                by + random.uniform(-offset, offset))

    p0, p3 = start, (x, y)
    p1, p2 = _ctrl(random.uniform(0.25, 0.4)), _ctrl(random.uniform(0.6, 0.75))

    steps = max(14, int(dist / 10))
    for i in range(1, steps + 1):
        t = _ease(i / steps)
        px, py = _bezier(t, p0, p1, p2, p3)
        pydirectinput.moveTo(int(round(px)), int(round(py)))
        # 每步时长加轻微抖动，避免节奏过于均匀
        time.sleep((duration / steps) * random.uniform(0.7, 1.3))

    # 收尾精确落到目标点
    pydirectinput.moveTo(x, y)
    time.sleep(rnd(MOVE_DELAY))


def click(x, y, button="left"):
    """在屏幕绝对坐标点击。"""
    state.check()
    move(x, y)
    time.sleep(rnd(CLICK_DELAY))
    pydirectinput.click(button=button)
    time.sleep(rnd(CLICK_DELAY))


def click_target(win, target, button="left"):
    """target 是【相对窗口】的单点或矩形，自动随机落点并换算成屏幕坐标后点击。"""
    rx, ry = _resolve_point(target)
    click(*win.to_screen(rx, ry), button=button)


def rclick_target(win, target):
    click_target(win, target, button="right")


def click_template(win, center, tpl_size, spread=None):
    """模板命中后在中心附近随机取点点击。
    center 是【相对窗口】的命中中心，tpl_size 是模板 (宽,高)。"""
    if spread is None:
        spread = TEMPLATE_CLICK_SPREAD
    cx, cy = int(center[0]), int(center[1])
    w, h = tpl_size
    dx = max(0, int(w / 2 * spread))
    dy = max(0, int(h / 2 * spread))
    rx = cx + random.randint(-dx, dx) if dx else cx
    ry = cy + random.randint(-dy, dy) if dy else cy
    click(*win.to_screen(rx, ry))


def cast_skills():
    """依次按宏里的技能键（来自 鼠标宏.png：4,2,1,3）。"""
    for k in SKILL_KEYS:
        state.check()
        pydirectinput.keyDown(k)
        time.sleep(SKILL_PRESS)
        pydirectinput.keyUp(k)
        time.sleep(SKILL_PRESS)


def _cursor_to_dir(win, angle_deg, radius=None):
    """把光标摆到屏幕中心朝 angle_deg 方向 radius 像素处。
    角度（屏幕坐标，y 向下）：0=右, 90=下, 180=左, 270=上。"""
    if radius is None:
        radius = STEER_RADIUS
    if win.rect is None:
        win.locate()
    _, _, w, h = win.rect
    cx, cy = w / 2.0, h / 2.0
    rad = math.radians(angle_deg)
    move(*win.to_screen(cx + radius * math.cos(rad), cy + radius * math.sin(rad)))


def move_attack(win, angle_deg=None, duration=1.0, radius=None):
    """复刻移动+攻击宏：可选朝 angle_deg 方向摆光标，按住右键(移动+普攻)，
    期间循环放技能 duration 秒。angle_deg=None 则原地朝当前光标攻击。"""
    state.check()
    if angle_deg is not None:
        _cursor_to_dir(win, angle_deg, radius)
    pydirectinput.mouseDown(button=MOVE_BUTTON)
    try:
        t_end = time.time() + duration
        while time.time() < t_end:
            state.check()
            cast_skills()
    finally:
        pydirectinput.mouseUp(button=MOVE_BUTTON)


def replay_path(win, path, time_scale=1.0, jitter=0, skill_interval=0.5, cast_skills=True):
    """回放录制的鼠标轨迹到 Boss 房。
    path = [[t, x, y], ...]（t 秒，x/y 为窗口相对坐标）。
    全程按住右键(移动)，按录制时序移动光标；cast_skills=True 时途中周期放技能。"""
    if not path:
        return
    state.check()
    start_t = path[0][0]
    # 先把光标移到首点再按住右键，避免在旧位置原地施法/卡住
    p0 = path[0]
    pydirectinput.moveTo(*win.to_screen(int(p0[1]), int(p0[2])))
    pydirectinput.mouseDown(button=MOVE_BUTTON)
    try:
        t0 = time.time()
        last_skill = 0.0
        si = 0
        for point in path:
            state.check()
            pt, x, y = point[0], point[1], point[2]
            target = (pt - start_t) * time_scale
            while time.time() - t0 < target:
                state.check()
                time.sleep(0.005)
            if jitter:
                x += random.randint(-jitter, jitter)
                y += random.randint(-jitter, jitter)
            pydirectinput.moveTo(*win.to_screen(int(x), int(y)))
            if cast_skills:
                now = time.time()
                if now - last_skill >= skill_interval:
                    k = SKILL_KEYS[si % len(SKILL_KEYS)]
                    si += 1
                    pydirectinput.keyDown(k)
                    time.sleep(0.015)
                    pydirectinput.keyUp(k)
                    last_skill = now
    finally:
        pydirectinput.mouseUp(button=MOVE_BUTTON)


def play_events(win, events):
    """原样重放录制的全输入事件（光标移动 + 右键按下/抬起 + 技能键按下/抬起）。
    events = [[t,'move',x,y], [t,'rdown'], [t,'rup'], [t,'key','4','down'], ...]
    全程连续回放，时序与你真人一致。"""
    if not events:
        return
    state.check()
    held_keys = set()
    right_down = False
    t0 = time.time()
    start = events[0][0]
    try:
        for ev in events:
            state.check()
            target = ev[0] - start
            while time.time() - t0 < target:
                state.check()
                time.sleep(0.005)
            kind = ev[1]
            if kind == "move":
                pydirectinput.moveTo(*win.to_screen(int(ev[2]), int(ev[3])))
            elif kind == "rdown":
                pydirectinput.mouseDown(button=MOVE_BUTTON)
                right_down = True
            elif kind == "rup":
                pydirectinput.mouseUp(button=MOVE_BUTTON)
                right_down = False
            elif kind == "key":
                k, et = ev[2], ev[3]
                if et == "down":
                    pydirectinput.keyDown(k)
                    held_keys.add(k)
                else:
                    pydirectinput.keyUp(k)
                    held_keys.discard(k)
    finally:
        for k in list(held_keys):
            try:
                pydirectinput.keyUp(k)
            except Exception:
                pass
        if right_down:
            try:
                pydirectinput.mouseUp(button=MOVE_BUTTON)
            except Exception:
                pass


def key(k, hold=None):
    pydirectinput.keyDown(k)
    time.sleep(hold if hold is not None else rnd((0.04, 0.09)))
    pydirectinput.keyUp(k)


def hotkey(*keys):
    for k in keys:
        pydirectinput.keyDown(k)
        time.sleep(0.03)
    for k in reversed(keys):
        pydirectinput.keyUp(k)
        time.sleep(0.03)


def scroll(amount):
    """正数上滚，负数下滚。"""
    pydirectinput.scroll(amount)


def paste_text(text):
    """清空输入框并粘贴文本（解决中文没法直接打字）。"""
    pyperclip.copy(text)
    time.sleep(0.1)
    hotkey('ctrl', 'a')
    time.sleep(0.05)
    hotkey('ctrl', 'v')
    time.sleep(0.15)


def clear_text():
    hotkey('ctrl', 'a')
    time.sleep(0.05)
    key('delete')
    time.sleep(0.1)
