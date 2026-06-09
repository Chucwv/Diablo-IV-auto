# -*- coding: utf-8 -*-
"""蹭车进黄门的状态机：开社交 -> 搜好友 -> 加入小队 -> 接受传送 -> 离开小队。

对应你给的截图：
  1.png 顶栏“社交”   2/3.png 好友列表搜索   4.png 右键“加入小队”
  5.png 传送确认“接受”   6.png 进图后右键自己头像“离开小队”
"""
import time
import vision as v
import control as c
import state
import config as cfg


def _click_template(win, key, pt):
    """模板命中后在中心附近随机落点点击（避免每次都点同一像素）。"""
    c.click_template(win, pt, v.size(cfg.TEMPLATES[key]))


def open_social(win):
    """Tab 开菜单 -> 点社交。"""
    state.check()
    c.key('tab')
    time.sleep(1.0)
    pt = v.find(win, cfg.TEMPLATES["social_tab"], cfg.THRESHOLD)
    if pt:
        _click_template(win, "social_tab", pt)
    elif cfg.COORDS["social_tab"]:
        c.click_target(win, cfg.COORDS["social_tab"])
    else:
        raise RuntimeError("找不到“社交”按钮：裁 social_tab.png 模板，或标定 COORDS['social_tab']")
    c.sleep_action()


def search_friend(win, name):
    """点搜索框，粘贴好友名。"""
    state.check()
    if not cfg.COORDS["search_box"]:
        raise RuntimeError("未标定 COORDS['search_box']")
    print(f"[party] 搜索好友：{name}")
    c.click_target(win, cfg.COORDS["search_box"])
    time.sleep(0.2)
    c.paste_text(name)
    time.sleep(0.6)


def clear_search(win):
    if cfg.COORDS["search_box"]:
        c.click_target(win, cfg.COORDS["search_box"])
        c.clear_text()
        time.sleep(0.4)


def _check_party_full(win):
    """检查是否弹出“队伍已满”警告。模板不存在时视为没满。"""
    try:
        return v.wait_for(win, cfg.TEMPLATES["party_full"], timeout=2, threshold=cfg.THRESHOLD)
    except FileNotFoundError:
        return None


def _try_join_at(win, friend_target):
    """右键好友 -> 加入小队 -> （查队伍满？）-> 接受 -> 进图 -> 离开小队。
    返回："ok" 成功 / "full" 队伍已满需重来 / "fail" 此好友不行，换下一个。"""
    state.check()
    c.rclick_target(win, friend_target)
    time.sleep(0.5)
    pt = v.wait_for(win, cfg.TEMPLATES["join_party"], timeout=3, threshold=cfg.THRESHOLD)
    if not pt:
        c.key('esc')
        return "fail"
    _click_template(win, "join_party", pt)
    c.sleep_action()

    # 队伍已满警告：按两下 Esc，整个任务重来
    if _check_party_full(win):
        print("[party] 队伍已满，按两下 Esc 后重新开始")
        c.key('esc'); time.sleep(0.3)
        c.key('esc'); time.sleep(0.3)
        return "full"

    if not accept_teleport(win):
        return "fail"
    wait_map_loaded(win)
    return "ok" if leave_party(win) else "fail"


def accept_teleport(win):
    """点传送确认框：accept 和 agree 两种框任一出现都点（有时会是不同的框）。
    框是横向滑出的，先等 ACCEPT_PREWAIT 秒动画到位再识别。"""
    state.check()
    time.sleep(cfg.ACCEPT_PREWAIT)
    end = time.time() + 8
    while time.time() < end:
        state.check()
        for key in ("accept", "agree"):
            try:
                pt = v.find(win, cfg.TEMPLATES[key], cfg.THRESHOLD)
            except FileNotFoundError:
                pt = None
            if pt:
                _click_template(win, key, pt)
                c.sleep_action()
                return True
        time.sleep(0.4)
    print("[party] 没等到传送“接受/同意”框")
    return False


def wait_map_loaded(win, wait=8):
    """等地图加载。分段 sleep 以便 F12/停止能及时打断。"""
    print("[party] 传送中，等待加载……")
    end = time.time() + wait
    while time.time() < end:
        state.check()
        time.sleep(0.2)
    return True


def leave_party(win):
    """Tab 开菜单 -> 点社交（同 open_social）-> 点社交界面里的“离开小队”按钮。
    leave_party.png 模板请裁社交界面顶部那个“离开小队”按钮（参照 5.png）。"""
    state.check()
    open_social(win)
    pt = v.wait_for(win, cfg.TEMPLATES["leave_party"], timeout=6, threshold=cfg.THRESHOLD)
    if not pt:
        print("[party] 社交界面没找到“离开小队”按钮（模板对不对？阈值太高？）")
        return False
    _click_template(win, "leave_party", pt)
    c.sleep_action()

    # 离开小队后的确认框：点“接受”(agree.png)
    pt = v.wait_for(win, cfg.TEMPLATES["agree"], timeout=5, threshold=cfg.THRESHOLD)
    if not pt:
        print("[party] 没等到离开小队的确认框(agree)")
        return False
    _click_template(win, "agree", pt)
    c.sleep_action()
    print("[party] 已离开小队，单独留在黄门")
    return True


def join_gold_road(win, friend_names=None, max_restarts=30):
    """完整一轮蹭车。friend_names 不传则用 config.FRIEND_NAMES。成功返回 True。
    遇到“队伍已满”会按两下 Esc 后整轮重来，最多 max_restarts 次。"""
    names = friend_names if friend_names else cfg.FRIEND_NAMES

    for attempt in range(max_restarts):
        state.check()
        if attempt:
            print(f"[party] 第 {attempt + 1} 次尝试……")
        open_social(win)
        restart = False

        # 1) 按好友名依次搜索
        for name in names:
            if not name or name.startswith("好友名"):
                continue
            state.check()
            search_friend(win, name)
            result = _try_join_at(win, cfg.COORDS["first_friend"])
            if result == "ok":
                return True
            if result == "full":
                restart = True
                break
            # "fail" -> 换下一个好友
        if restart:
            continue

        # 2) OCR 兜底：滚动好友列表找在黄门的人
        try:
            import ocr
            clear_search(win)
            pt = ocr.find_friend_on_gold_road(win)
            if pt:
                result = _try_join_at(win, pt)
                if result == "ok":
                    return True
                if result == "full":
                    continue
        except state.Stopped:
            raise
        except Exception as e:
            print(f"[party] OCR 兜底失败：{e}")

        # 没有“满”，但所有好友都没进去 -> 放弃
        print("[party] 所有好友都没能加入，停止")
        return False

    print(f"[party] 连续 {max_restarts} 次队伍已满，停止")
    return False
