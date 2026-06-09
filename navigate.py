# -*- coding: utf-8 -*-
"""导航 + 战斗状态机。

一轮：导航到 Boss 房 -> 打 Boss -> 打地精 -> 捡掉落。
移动+攻击复刻自 鼠标宏.png（control.move_attack：按住右键移动 + 放技能 4,2,1,3）。

阶段判定优先用模板（boss_bar.png）；没有模板时降级为按时长跑，保证能端到端运行。
"""
import os
import glob
import json
import time
import random
import cv2
import numpy as np

import state
import control as c
import vision as v
import config as cfg


# ---------------- 录制轨迹回放 ----------------
def _load_random_path():
    """从 paths/ 随机选一条录制轨迹。返回 (文件名, 点列表) 或 (None, None)。"""
    files = glob.glob(os.path.join(cfg.PATHS_DIR, "*.json"))
    if not files:
        return None, None
    fn = random.choice(files)
    try:
        with open(fn, encoding="utf-8") as f:
            return os.path.basename(fn), json.load(f)
    except Exception as e:
        print(f"[nav] 读取轨迹失败 {fn}：{e}")
        return None, None


# ---------------- 小地图：用帧差判断有没有在前进 ----------------
def _minimap(win):
    if not cfg.MINIMAP_REGION:
        return None
    x, y, w, h = cfg.MINIMAP_REGION
    return win.grab()[y:y + h, x:x + w]


def _diff(a, b):
    """两帧小地图的平均像素差。越大=变化越多=在移动。"""
    if a is None or b is None or a.shape != b.shape:
        return None
    return float(np.mean(cv2.absdiff(a, b)))


# ---------------- Boss 血条检测 ----------------
def _has_boss_template():
    return os.path.exists(cfg.TEMPLATES.get("boss_bar", ""))


def _boss_present(win):
    """屏幕上方是否有 Boss 血条。无模板时返回 None（表示无法判定）。"""
    if not _has_boss_template():
        return None
    try:
        return v.find(win, cfg.TEMPLATES["boss_bar"], cfg.THRESHOLD) is not None
    except FileNotFoundError:
        return None


# ---------------- ① 走到 Boss 房 + 清怪（探路兜底，无录制时用） ----------------
def _explore_to_boss(win):
    """没有录制轨迹时的兜底：沿走廊探路前进，直到检测到 Boss 血条（或超时/探完）。"""
    if not cfg.MINIMAP_REGION:
        print("[nav] 未标定小地图区域，无法判断卡墙，将直线探路（建议标定）")

    heading = cfg.HEADINGS[0]
    t_end = time.time() + cfg.NAV_TO_BOSS_TIME
    stuck_count = 0

    while time.time() < t_end:
        state.check()

        # 到达判定：Boss 血条出现
        if _boss_present(win) is True:
            print("[nav] 检测到 Boss 血条，到达 Boss 房")
            return True

        before = _minimap(win)
        c.move_attack(win, angle_deg=heading, duration=cfg.MOVE_BURST)
        after = _minimap(win)

        d = _diff(before, after)
        if d is not None and d < cfg.STUCK_DIFF:
            stuck_count += 1
            heading = (heading + random.choice([45, -45, 90, -90, 135])) % 360
            print(f"[nav] 卡住(diff={d:.1f})，转向 {heading:.0f}°")
            if stuck_count >= 8:
                print("[nav] 多次卡住，可能到死角")
                stuck_count = 0
        else:
            # 在前进，方向上加轻微随机摆动，自然地跟走廊
            heading = (heading + random.uniform(-12, 12)) % 360

    # 没有 Boss 模板时，跑满时长即视为已抵达，进入战斗阶段
    if not _has_boss_template():
        print("[nav] 无 Boss 模板，按时长探路结束，进入战斗阶段")
        return True
    print("[nav] 找 Boss 超时")
    return False


# ---------------- ② 打 Boss ----------------
def fight_boss(win):
    """原地朝前方持续移动+攻击，直到 Boss 血条消失（或超时）。"""
    t_end = time.time() + cfg.BOSS_FIGHT_TIME
    print("[boss] 开打 Boss")
    while time.time() < t_end:
        state.check()
        if _boss_present(win) is False:
            print("[boss] Boss 血条消失，判定击杀")
            return True
        c.move_attack(win, angle_deg=cfg.BOSS_DIR, duration=cfg.MOVE_BURST)
    print("[boss] 打 Boss 到时（无模板则按时长结束）")
    return True


# ---------------- ③ 打地精 ----------------
def fight_goblins(win):
    """Boss 死后地精刷出，在房间里转着方向清怪一段时间。"""
    print("[goblin] 清地精")
    t_end = time.time() + cfg.GOBLIN_FIGHT_TIME
    dirs = [cfg.BOSS_DIR, 0, 90, 180, 270, 45, 135, 225, 315]
    i = 0
    while time.time() < t_end:
        state.check()
        c.move_attack(win, angle_deg=dirs[i % len(dirs)], duration=cfg.MOVE_BURST)
        i += 1
    print("[goblin] 地精阶段结束")
    return True


# ---------------- ④ 捡掉落 + 整理背包 ----------------
def loot(win):
    """捡掉落（颜色识别，排除队友名/avoid）-> 开背包右键 pack 物品 -> 再捡一轮。"""
    import loot as lootmod
    lootmod.pickup_loot(win, min_time=cfg.LOOT_MIN_TIME)    # 第一轮
    lootmod.manage_inventory(win)
    lootmod.pickup_loot(win, min_time=cfg.LOOT_MIN_TIME_2)  # 整理后再捡一轮
    return True


# ---------------- 一轮完整刷图 ----------------
def farm_round(win):
    """进图后调用。
    有录制轨迹：回放（已含走位+清怪）-> 捡东西。
    无录制轨迹：探路 -> 打 Boss -> 打地精 -> 捡东西。"""
    # 等读图：进黄门后地图加载需要时间，加载完再开始回放
    print(f"[farm] 等待读图 {cfg.MAP_LOAD_WAIT} 秒……")
    t_end = time.time() + cfg.MAP_LOAD_WAIT
    while time.time() < t_end:
        state.check()
        time.sleep(0.2)

    fn, path = _load_random_path()
    if path:
        if isinstance(path[0][1], str):
            # 新格式：全输入事件，原样重放
            print(f"[farm] 重放事件 {fn}（{len(path)} 事件，{path[-1][0]:.1f}秒）")
            c.play_events(win, path)
        else:
            # 旧格式：仅光标轨迹
            ts = random.uniform(*cfg.REPLAY_TIME_SCALE)
            print(f"[farm] 回放光标轨迹 {fn}（{len(path)} 点，时间×{ts:.2f}）")
            c.replay_path(win, path, time_scale=ts,
                          jitter=cfg.REPLAY_JITTER,
                          skill_interval=cfg.REPLAY_SKILL_INTERVAL,
                          cast_skills=cfg.REPLAY_CAST_SKILLS)
        print("[farm] 回放完成（含清怪），开始捡东西")
        loot(win)
        print("[farm] 本轮完成")
        return True

    # 无录制：探路 + 分阶段战斗
    if not _explore_to_boss(win):
        return False
    fight_boss(win)
    fight_goblins(win)
    loot(win)
    print("[farm] 本轮刷图完成")
    return True
