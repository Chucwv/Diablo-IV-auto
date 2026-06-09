# -*- coding: utf-8 -*-
"""全局配置。坐标都是【相对游戏窗口左上角】的像素，用 capture_tool.py 的 F9 记录后填进来。"""
import os
import sys


def _base_dir():
    """程序数据根目录：打包成 exe 后是 exe 所在目录，开发时是本文件所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()


def _p(*parts):
    return os.path.join(BASE_DIR, *parts)


# 游戏窗口标题（用于自动定位窗口，支持移动窗口）
WINDOW_TITLE = "暗黑破坏神IV"

# ============ 蹭车好友 ============
# 按顺序尝试，搜到就用。中文名也行（靠剪贴板粘贴搜索）。
FRIEND_NAMES = ["好友名1", "好友名2"]

# OCR 兜底用：好友状态里出现这些关键词就认为他在黄门
GOLD_ROAD_KEYWORDS = ["金币之路", "黄金通道", "金币"]

# 进图后右上角地图名关键词（确认已加载，可选 OCR）
MAP_LOADED_KEYWORD = "金币之路"

# ============ 识别参数 ============
THRESHOLD = 0.80            # 模板匹配阈值（0~1，越高越严格）
ACCEPT_PREWAIT = 1.0       # “接受”框是横向滑出的，先等这么多秒动画到位再截图识别（秒）

# ============ 移动+攻击（复刻自 鼠标宏.png） ============
# 宏内容：按住右键(朝光标移动+普攻) + 依次放技能 4,2,1,3
MOVE_BUTTON = "right"      # 按住=朝光标移动+攻击
SKILL_KEYS = ["4", "2", "1", "3"]  # 宏里依次按的技能键
SKILL_PRESS = 0.03        # 每个技能键按下/间隔时长（秒）
STEER_RADIUS = 300        # 光标离屏幕中心多远表示移动方向（像素）

# ============ 导航 / 战斗 ============
MAP_LOAD_WAIT = 10         # 进黄门后等待读图的秒数，读完再开始回放轨迹
MINIMAP_REGION = None      # (x,y,w,h) 小地图区域（相对窗口），GUI 标两个角后自动算
MOVE_BURST = 0.8           # 每次朝一个方向移动+攻击的时长（秒）
STUCK_DIFF = 3.0           # 小地图帧差均值低于此 = 没动(卡墙)
NAV_TO_BOSS_TIME = 120     # 找 Boss 房最长时间（秒）
BOSS_FIGHT_TIME = 60       # 打 Boss 最长时间（秒）
GOBLIN_FIGHT_TIME = 25     # 打地精时长（秒）
LOOT_TIME = 12            # 捡掉落/原地扫荡时长（秒）（无颜色识别时的兜底）

# ---- OCR：确认识别出名字才捡，并打印名字（过滤掉非文字色块）----
OCR_ENABLE = True
# 优先用随程序打包的 Tesseract（BASE_DIR/Tesseract-OCR/），没有再用系统安装的
_BUNDLED_TESS = _p("Tesseract-OCR", "tesseract.exe")
TESSERACT_EXE = _BUNDLED_TESS if os.path.exists(_BUNDLED_TESS) else r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA_DIR = _p("tessdata")   # 放 chi_sim.traineddata 的目录
OCR_MIN_CJK = 2             # 至少识别出几个汉字才认为是真名字
OCR_REQUIRE_NAME = True     # True=只捡能读出名字的(少点错,但可能漏远处小字)；False=照样捡,只打印名字
# 名字里含这些词的一律不捡（OCR 读出名字后按子串匹配）。比 avoid 图片更省事
AVOID_NAME_KEYWORDS = ["符印"]

# ---- 掉落颜色识别（自动找彩色文字标签点击捡，不用做模板） ----
LOOT_REGION = None         # (x,y,w,h) 只在此区域内捡（相对窗口），GUI 标两个角后自动算；None=用下面的排除区
LOOT_MAX_CLICKS = 80       # 一轮最多点击多少次掉落（安全上限）
LOOT_MIN_TIME = 45         # 第一轮捡东西至少持续多少秒（期间反复扫描拾取）
LOOT_MIN_TIME_2 = 20       # 整理背包后第二轮捡东西的最短时间（秒）
LOOT_CLICK_GAP = (0.35, 0.6)  # 每次点击之间的随机间隔（秒，留时间走过去捡）
# 必捡材料（最高优先级，先于一切其它掉落）。templates/must*.png
MUST_GLOB = _p("templates", "must*.png")
MUST_THRESHOLD = 0.82
# 队友名字模板（排除，避免点到队友名）。裁一张“拉赫尔”存这里；没有则不排除
LOOT_NAME_TEMPLATE = _p("templates", "teammate_name.png")
# 不捡的掉落：avoid/ 里每张图是一种要避开的标签（只裁不变的文字，别带会变的数字）
AVOID_DIR = _p("avoid")
AVOID_THRESHOLD = 0.85     # avoid 模板匹配阈值（0.85 能排除真目标又不误伤相似文字）
AVOID_MARGIN = 10          # 排除范围外扩像素

# ---- 捡完整理背包：开背包右键 pack 物品 ----
INVENTORY_KEY = "c"        # 打开背包的键
PACK_GLOB = _p("templates", "pack*.png")  # 背包里要右键用掉的物品（pack1.png/pack2.png… 都会用）
PACK_THRESHOLD = 0.83
PACK_CLICK_GAP = (0.2, 0.4)
PACK_PASSES = 8            # 最多重扫几遍背包（直到没有匹配物品，应对右键后位置变化）
# 标签文字尺寸过滤（像素）
LOOT_BOX_H = (10, 38)
LOOT_BOX_W = (22, 420)
# 框内颜色像素密度：文字是稀疏笔画(~0.2-0.4)，岩浆是实心色块(>0.6)。用来滤掉岩浆误检
LOOT_TEXT_DENSITY = (0.12, 0.50)
# 不识别的 UI 区域（按窗口比例 x0,y0,x1,y1）：技能栏/小地图/队伍框/顶部/右侧信息栏
LOOT_BLOCK_ZONES = [
    (0.0, 0.86, 1.0, 1.0),
    (0.78, 0.0, 1.0, 0.30),
    (0.0, 0.0, 0.14, 0.55),
    (0.0, 0.0, 1.0, 0.05),
    (0.80, 0.30, 1.0, 0.62),
]
BOSS_DIR = 270            # 打 Boss/地精时光标朝向（270=屏幕上方=前方）
HEADINGS = [270, 315, 45, 0, 180, 225, 135, 90]  # 候选移动方向，先朝前(上)

# ============ 录制轨迹回放（到 Boss 房） ============
PATHS_DIR = _p("paths")    # 录制的轨迹文件目录
RECORD_HZ = 30             # 录制采样频率（点/秒）
REPLAY_TIME_SCALE = (1.0, 1.0)  # 回放整体时间缩放；(1.0,1.0)=忠实回放，不随机（避免走偏撞墙）
REPLAY_JITTER = 0          # 回放每个点的像素抖动；0=不抖动（避免分叉口走偏撞墙）
REPLAY_CAST_SKILLS = True  # 回放途中是否放技能（怀疑技能定身时设 False 测试纯走路）
REPLAY_SKILL_INTERVAL = 0.5   # 回放途中每隔多久放一个技能（秒）；调大=放得少

# ============ 热键 ============
STOP_HOTKEY = "f12"        # 全局停止热键：随时按下立刻停止运行

# ============ 行为拟人化（防机械化） ============
CLICK_DELAY = (0.06, 0.20)   # 每次点击前后的随机停顿区间（秒）
MOVE_DELAY  = (0.05, 0.14)   # 移动鼠标后的随机停顿
ACTION_GAP  = (0.4, 0.9)     # 大步骤之间的随机停顿
MOVE_DURATION = (0.15, 0.55) # 贝塞尔轨迹整段移动耗时区间（按距离在区间内取值）
MOVE_CURVE   = 0.22          # 弧度系数：控制点偏离直线的幅度（占移动距离的比例）
# 在框内随机落点时，距离边缘至少留这么多像素，避免点到框外
CLICK_PADDING = 6
# 模板命中后，在中心附近随机抖动的幅度（占模板宽/高的比例，0=只点正中心）
TEMPLATE_CLICK_SPREAD = 0.35

# ============ 标定坐标（相对窗口，F9 记录后填） ============
# 单点用 (x, y)；想"框内随机点"用 (x, y, w, h) 表示一个矩形区域，
# control.click 会在该矩形内随机取点。
COORDS = {
    "social_tab":   None,   # 顶栏“社交”按钮（也可留 None 用模板）
    "search_box":   None,   # 好友列表搜索框，建议填矩形 (x,y,w,h)
    "first_friend": None,   # 搜索后第一条好友行，建议填矩形 (x,y,w,h)
    # 进图后队伍头像中心，从上到下，逐个右键找“离开小队”
    "avatars":      [],     # 例：[(120, 95), (120, 165), (120, 235), (120, 305)]
}

# ============ OCR 兜底用的好友列表几何（标定后填） ============
FRIEND_LIST_REGION = None      # (x, y, w, h) 好友列表整体区域（相对窗口）
FRIEND_ROW_HEIGHT  = 78        # 每条好友行的高度（像素，需微调）

# ============ 模板路径 ============
TEMPLATES = {
    "social_tab":  _p("templates", "social_tab.png"),   # 顶栏“社交”
    "join_party":  _p("templates", "join_party.png"),   # 右键菜单“加入小队”
    "accept":      _p("templates", "accept.png"),        # 传送确认框“接受”（横向滑出）
    "leave_party": _p("templates", "leave_party.png"),  # 社交界面“离开小队”按钮（参照 5.png）
    "agree":       _p("templates", "agree.png"),         # 离开小队后的确认框“接受”
    "party_full":  _p("templates", "party_full.png"),   # 加入小队时“队伍已满”警告页特征
    "boss_bar":    _p("templates", "boss_bar.png"),     # 屏幕上方 Boss 血条（判定到达/击杀）
}

# ============ 自动载入 GUI 标定结果（calib.json），覆盖上面的 None ============
try:
    import calibration as _cal
    _d = _cal.load()
    for _k in ("social_tab", "search_box", "first_friend"):
        if _d.get(_k):
            COORDS[_k] = tuple(_d[_k])
    if _d.get("avatars"):
        COORDS["avatars"] = [tuple(p) for p in _d["avatars"]]
    if _d.get("friend_names"):
        FRIEND_NAMES = _d["friend_names"]
    _tl, _br = _d.get("minimap_tl"), _d.get("minimap_br")
    if _tl and _br:
        MINIMAP_REGION = (int(_tl[0]), int(_tl[1]),
                          int(_br[0] - _tl[0]), int(_br[1] - _tl[1]))
    _ltl, _lbr = _d.get("loot_tl"), _d.get("loot_br")
    if _ltl and _lbr:
        LOOT_REGION = (int(_ltl[0]), int(_ltl[1]),
                       int(_lbr[0] - _ltl[0]), int(_lbr[1] - _ltl[1]))
except Exception as _e:
    print("载入 calib.json 失败：", _e)

# ====== 外部可调设置：exe 旁边放 settings.json 即可覆盖上面的配置（打包后也能改）======
# 例：{"STOP_HOTKEY": "end", "THRESHOLD": 0.78, "LOOT_MIN_TIME": 60}
try:
    _sf = _p("settings.json")
    if os.path.exists(_sf):
        import json as _json
        with open(_sf, encoding="utf-8") as _f:
            _user = _json.load(_f)
        _applied = []
        for _k, _v in _user.items():
            if _k.startswith("_"):
                continue
            if _k in globals():
                globals()[_k] = _v
                _applied.append(_k)
        if _applied:
            print("[设置] settings.json 已覆盖：", _applied)
except Exception as _e:
    print("载入 settings.json 失败：", _e)
