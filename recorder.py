# -*- coding: utf-8 -*-
"""录制“走到 Boss 房 + 清怪”的【全部输入事件】，存到 paths/pathN.json，脚本随机选一条原样重放。

录的是：光标移动 + 右键按下/抬起 + 技能键(1/2/3/4)按下/抬起，都带时间戳。
比只录光标更忠实——技能/右键的时刻和你真人一致，回放走位不漂移。

以管理员身份运行：python recorder.py
流程：
  1. 蹭车进图、读完图、站在出生点
  2. 按 F7 开始录制
  3. 用你平时的方式（中键宏）走到 Boss 房并清怪
  4. 完了按 F7 停止，自动存成 paths/path1.json、path2.json……
  5. 多录几条不同走法，回放随机选一条
  F10 退出

提示：录制为「完全正确」的关键——见文件末尾的 RECORD_TIPS。
"""
import os
import time
import json
import keyboard
import mouse
from window import GameWindow
import config as cfg

os.makedirs(cfg.PATHS_DIR, exist_ok=True)


def next_filename():
    i = 1
    while os.path.exists(os.path.join(cfg.PATHS_DIR, f"path{i}.json")):
        i += 1
    return os.path.join(cfg.PATHS_DIR, f"path{i}.json")


def main():
    win = GameWindow()
    win.locate()
    l, t, _, _ = win.rect
    skills = set(str(k) for k in cfg.SKILL_KEYS) | {"1", "2", "3", "4"}
    print(f"游戏窗口 @({l},{t})   技能键={sorted(skills)}")
    print("F7 = 开始/停止录制    F10 = 退出")

    st = {"on": False, "events": [], "t0": 0.0, "mh": None, "kh": None}

    def on_mouse(e):
        if not st["on"]:
            return
        now = round(time.time() - st["t0"], 3)
        if isinstance(e, mouse.MoveEvent):
            st["events"].append([now, "move", e.x - l, e.y - t])
        elif isinstance(e, mouse.ButtonEvent) and e.button == "right":
            st["events"].append([now, "rdown" if e.event_type == "down" else "rup"])

    def on_key(e):
        if not st["on"]:
            return
        if e.name in skills:
            now = round(time.time() - st["t0"], 3)
            st["events"].append([now, "key", e.name, e.event_type])

    def toggle():
        if not st["on"]:
            st["events"] = []
            st["t0"] = time.time()
            st["mh"] = mouse.hook(on_mouse)
            st["kh"] = keyboard.hook(on_key)
            st["on"] = True
            print("● 开始录制：走到 Boss 房并清怪，完了按 F7 停止")
        else:
            st["on"] = False
            try:
                mouse.unhook(st["mh"])
            except Exception:
                pass
            try:
                keyboard.unhook(st["kh"])
            except Exception:
                pass
            ev = st["events"]
            if not ev:
                print("■ 没采到事件，未保存")
                return
            nmove = sum(1 for x in ev if x[1] == "move")
            nbtn = sum(1 for x in ev if x[1] in ("rdown", "rup"))
            nkey = sum(1 for x in ev if x[1] == "key")
            fn = next_filename()
            with open(fn, "w", encoding="utf-8") as f:
                json.dump(ev, f)
            print(f"■ 已保存 {fn}：移动={nmove} 右键={nbtn} 技能键={nkey} 时长{ev[-1][0]:.1f}秒")
            if nbtn == 0:
                print("  ⚠ 没录到右键事件！你的宏可能绕过了系统钩子，告诉我，需换方案")
            if nkey == 0:
                print("  ⚠ 没录到技能键事件！同上")

    stop = {"q": False}
    keyboard.add_hotkey("f7", toggle)
    keyboard.add_hotkey("f10", lambda: stop.__setitem__("q", True))

    while not stop["q"]:
        time.sleep(0.05)
    if st["on"]:
        toggle()
    keyboard.unhook_all()
    print("退出")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("已中断")
