# -*- coding: utf-8 -*-
"""暗黑4 蹭车进黄门 —— 可视化程序。

功能：输入好友名、标定坐标（F9 记录鼠标位置）、设置轮数与阈值、
一键开始/停止、实时日志。后台线程执行，不卡界面。

请【以管理员身份】运行：python app.py
"""
import os
import sys
import glob
import json
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox

import keyboard
import mouse

import state
import config as cfg
import control
import calibration
from window import GameWindow
from party import join_gold_road
from navigate import farm_round


# 标定目标：界面显示名 -> config.COORDS 的键
CAL_TARGETS = {
    "搜索框": "search_box",
    "第一条好友行": "first_friend",
    "社交按钮(可选)": "social_tab",
    "小地图左上角": "minimap_tl",
    "小地图右下角": "minimap_br",
    "捡物区域左上角": "loot_tl",
    "捡物区域右下角": "loot_br",
}


class _QueueWriter:
    """把 print 重定向到 GUI 日志框（线程安全）。"""
    def __init__(self, q):
        self.q = q

    def write(self, s):
        if s:
            self.q.put(s)

    def flush(self):
        pass


def preflight():
    """开跑前自检：模板文件 / 关键坐标是否就绪，返回警告列表。"""
    warns = []
    for key in ("social_tab", "join_party", "accept", "leave_party", "agree", "party_full"):
        p = cfg.TEMPLATES[key]
        if not os.path.exists(p):
            warns.append(f"缺模板：{p}")
    for key in ("search_box", "first_friend"):
        if not cfg.COORDS.get(key):
            warns.append(f"未标定坐标：COORDS['{key}']")
    return warns


class App:
    def __init__(self, root):
        self.root = root
        self.log_q = queue.Queue()
        self.worker = None
        self._win_rect = None
        # 录制状态
        self._rec_on = False
        self._rec_events = []
        self._rec_t0 = 0.0
        self._rec_origin = (0, 0)
        self._rec_mh = None
        self._rec_kh = None
        # 直接用已保存的标定（calib.json）
        self.calib = calibration.load()

        root.title("暗黑4 蹭车进黄门")
        root.geometry("600x840")
        self._build()

        sys.stdout = _QueueWriter(self.log_q)
        sys.stderr = _QueueWriter(self.log_q)
        self.root.after(100, self._drain_log)
        self.root.after(150, self._startup_diag)

        # 注册全局热键（F9标定 / 停止 / F7录制），并打印结果便于排查
        for key, fn, name in (("f9", self._capture_point, "标定"),
                              (cfg.STOP_HOTKEY, self._hotkey_stop, "停止"),
                              ("f7", self._toggle_record, "录制")):
            try:
                keyboard.add_hotkey(key, fn)
                print(f"[热键] {name} = {key.upper()} 注册成功")
            except Exception as e:
                print(f"[热键] {name} = {key.upper()} 注册失败：{e}")

        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _startup_diag(self):
        """启动自检：是否管理员（不是的话热键/键鼠都会失效）。"""
        try:
            import ctypes
            admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            admin = False
        if admin:
            print("[启动] 管理员权限：是")
        else:
            print("[启动] ⚠ 管理员权限：否！热键(F12)和模拟键鼠都会失效，请右键以管理员身份运行")
        print(f"[启动] 停止热键 = {cfg.STOP_HOTKEY.upper()}（若被Steam/录屏overlay占用会失效）")

    # ---------------- 界面 ----------------
    def _build(self):
        pad = {"padx": 10, "pady": 3}

        top = ttk.Frame(self.root); top.pack(fill="x", **pad)
        ttk.Label(top, text="游戏窗口：").pack(side="left")
        self.win_status = tk.StringVar(value="未检测")
        ttk.Label(top, textvariable=self.win_status, foreground="gray").pack(side="left")
        ttk.Button(top, text="检测窗口", command=self._detect_window).pack(side="right")

        ttk.Label(self.root, text="好友名（每行一个，按顺序尝试；中文可）：").pack(anchor="w", **pad)
        self.names_text = tk.Text(self.root, height=4)
        self.names_text.pack(fill="x", padx=10)
        preset = [n for n in cfg.FRIEND_NAMES if n and not n.startswith("好友名")]
        if preset:
            self.names_text.insert("1.0", "\n".join(preset))

        # ---- 标定区 ----
        cal = ttk.LabelFrame(self.root, text="标定坐标（把鼠标移到游戏里的目标上，按 F9 记录）")
        cal.pack(fill="x", padx=10, pady=6)
        row1 = ttk.Frame(cal); row1.pack(fill="x", padx=6, pady=4)
        ttk.Label(row1, text="目标：").pack(side="left")
        self.cal_var = tk.StringVar(value="搜索框")
        ttk.Combobox(row1, textvariable=self.cal_var, values=list(CAL_TARGETS.keys()),
                     state="readonly", width=18).pack(side="left", padx=4)
        ttk.Button(row1, text="记录(F9)", command=self._capture_point).pack(side="left", padx=4)
        ttk.Button(row1, text="保存标定", command=self._save_calib).pack(side="right", padx=4)
        self.calib_view = tk.StringVar()
        ttk.Label(cal, textvariable=self.calib_view, foreground="#06c",
                  justify="left", wraplength=560).pack(anchor="w", padx=8, pady=(0, 6))
        self._refresh_calib_view()

        # ---- 录制轨迹区 ----
        rec = ttk.LabelFrame(self.root, text="录制轨迹（进图站出生点 → 开始录制 → 走到Boss房并清怪 → 停止）")
        rec.pack(fill="x", padx=10, pady=6)
        rrow = ttk.Frame(rec); rrow.pack(fill="x", padx=6, pady=4)
        self.rec_btn = ttk.Button(rrow, text="● 开始录制 (F7)", command=self._toggle_record)
        self.rec_btn.pack(side="left")
        self.rec_status = tk.StringVar(value=self._rec_status_text())
        ttk.Label(rrow, textvariable=self.rec_status, foreground="#06c").pack(side="left", padx=10)

        opt = ttk.Frame(self.root); opt.pack(fill="x", **pad)
        ttk.Label(opt, text="重复轮数(0=无限)：").pack(side="left")
        self.rounds_var = tk.StringVar(value="1")
        ttk.Spinbox(opt, from_=0, to=9999, width=6, textvariable=self.rounds_var).pack(side="left", padx=(0, 16))
        ttk.Label(opt, text="匹配阈值：").pack(side="left")
        self.thr_var = tk.StringVar(value=str(cfg.THRESHOLD))
        ttk.Entry(opt, width=6, textvariable=self.thr_var).pack(side="left")

        btns = ttk.Frame(self.root); btns.pack(fill="x", **pad)
        self.start_btn = ttk.Button(btns, text="▶ 开始", command=self._start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(btns, text="■ 停止", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left", padx=8)
        ttk.Button(btns, text="清空日志", command=self._clear_log).pack(side="right")

        ttk.Label(self.root, text="运行日志：").pack(anchor="w", padx=10)
        self.log = scrolledtext.ScrolledText(self.root, height=14, state="disabled")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        ttk.Label(
            self.root,
            text=f"停止：按 {cfg.STOP_HOTKEY.upper()} 或鼠标甩到屏幕左上角。⚠ 自动化违反游戏ToS，有封号风险，仅供学习。",
            foreground="#a00",
        ).pack(anchor="w", padx=10, pady=(0, 8))

    # ---------------- 日志 ----------------
    def _drain_log(self):
        try:
            while True:
                s = self.log_q.get_nowait()
                self.log.configure(state="normal")
                self.log.insert("end", s)
                self.log.see("end")
                self.log.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self._drain_log)

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    # ---------------- 窗口检测 ----------------
    def _detect_window(self):
        try:
            w = GameWindow()
            self._win_rect = w.locate()
            l, t, wd, ht = self._win_rect
            self.win_status.set(f"已找到 {wd}x{ht} @({l},{t})")
            print(f"[window] 已找到游戏窗口 {wd}x{ht} @({l},{t})")
        except Exception as e:
            self.win_status.set("未找到")
            print(f"[window] {e}")

    # ---------------- 录制轨迹 ----------------
    def _rec_status_text(self):
        n = len(glob.glob(os.path.join(cfg.PATHS_DIR, "*.json")))
        return f"已有 {n} 条轨迹" if not self._rec_on else "● 录制中…再按一次停止"

    def _next_path_file(self):
        os.makedirs(cfg.PATHS_DIR, exist_ok=True)
        i = 1
        while os.path.exists(os.path.join(cfg.PATHS_DIR, f"path{i}.json")):
            i += 1
        return os.path.join(cfg.PATHS_DIR, f"path{i}.json")

    def _rec_on_mouse(self, e):
        if not self._rec_on:
            return
        now = round(time.time() - self._rec_t0, 3)
        l, t = self._rec_origin
        if isinstance(e, mouse.MoveEvent):
            self._rec_events.append([now, "move", e.x - l, e.y - t])
        elif isinstance(e, mouse.ButtonEvent) and e.button == "right":
            self._rec_events.append([now, "rdown" if e.event_type == "down" else "rup"])

    def _rec_on_key(self, e):
        if not self._rec_on:
            return
        if e.name in ("1", "2", "3", "4"):
            now = round(time.time() - self._rec_t0, 3)
            self._rec_events.append([now, "key", e.name, e.event_type])

    def _toggle_record(self):
        # F7 来自键盘线程，统一回主线程处理
        self.root.after(0, self._do_toggle_record)

    def _do_toggle_record(self):
        if not self._rec_on:
            try:
                self._win_rect = GameWindow().locate()
            except Exception as ex:
                print(f"[录制] 找不到游戏窗口：{ex}")
                return
            self._rec_origin = (self._win_rect[0], self._win_rect[1])
            self._rec_events = []
            self._rec_t0 = time.time()
            self._rec_on = True
            self._rec_mh = mouse.hook(self._rec_on_mouse)
            self._rec_kh = keyboard.hook(self._rec_on_key)
            self.rec_btn.configure(text="■ 停止录制 (F7)")
            print("[录制] 开始：走到 Boss 房并清怪，完了再按 F7 / 点停止")
        else:
            self._rec_on = False
            try:
                mouse.unhook(self._rec_mh)
            except Exception:
                pass
            try:
                keyboard.unhook(self._rec_kh)
            except Exception:
                pass
            ev = self._rec_events
            self.rec_btn.configure(text="● 开始录制 (F7)")
            if ev:
                nmove = sum(1 for x in ev if x[1] == "move")
                nbtn = sum(1 for x in ev if x[1] in ("rdown", "rup"))
                nkey = sum(1 for x in ev if x[1] == "key")
                fn = self._next_path_file()
                with open(fn, "w", encoding="utf-8") as f:
                    json.dump(ev, f)
                print(f"[录制] 已保存 {os.path.basename(fn)}：移动={nmove} 右键={nbtn} 技能键={nkey} 时长{ev[-1][0]:.1f}秒")
                if nbtn == 0:
                    print("  ⚠ 没录到右键，宏可能绕过系统钩子")
            else:
                print("[录制] 没采到事件，未保存")
        self.rec_status.set(self._rec_status_text())

    # ---------------- 标定 ----------------
    def _capture_point(self):
        """记录当前鼠标位置（窗口相对坐标）到选中的目标。可被 F9 或按钮触发。"""
        try:
            if self._win_rect is None:
                self._win_rect = GameWindow().locate()
            x, y = control.get_cursor_pos()
            l, t, _, _ = self._win_rect
            rel = (x - l, y - t)
        except Exception as e:
            self.root.after(0, lambda: print(f"[标定] 失败：{e}（先点“检测窗口”）"))
            return
        # F9 来自键盘线程，更新界面要回主线程
        self.root.after(0, lambda: self._store_point(rel))

    def _store_point(self, rel):
        label = self.cal_var.get()
        key = CAL_TARGETS.get(label)
        self.calib[key] = list(rel)
        if key in ("search_box", "first_friend", "social_tab"):
            cfg.COORDS[key] = tuple(rel)
        # 两个角都齐了就即时算出区域（本次运行立即生效）
        tl, br = self.calib.get("minimap_tl"), self.calib.get("minimap_br")
        if tl and br:
            cfg.MINIMAP_REGION = (int(tl[0]), int(tl[1]),
                                  int(br[0] - tl[0]), int(br[1] - tl[1]))
        ltl, lbr = self.calib.get("loot_tl"), self.calib.get("loot_br")
        if ltl and lbr:
            cfg.LOOT_REGION = (int(ltl[0]), int(ltl[1]),
                               int(lbr[0] - ltl[0]), int(lbr[1] - ltl[1]))
        print(f"[标定] {label} -> 窗口相对坐标 {rel}")
        self._refresh_calib_view()

    def _refresh_calib_view(self):
        def fmt(v):
            return str(v) if v else "未标定"
        mm = str(cfg.MINIMAP_REGION) if cfg.MINIMAP_REGION else "未标定"
        lr = str(cfg.LOOT_REGION) if cfg.LOOT_REGION else "未标定"
        self.calib_view.set(
            f"搜索框: {fmt(self.calib.get('search_box'))}    "
            f"第一条好友行: {fmt(self.calib.get('first_friend'))}\n"
            f"社交按钮(可选): {fmt(self.calib.get('social_tab'))}\n"
            f"小地图区域: {mm}\n"
            f"捡物区域: {lr}"
        )

    def _save_calib(self):
        names = [n.strip() for n in self.names_text.get("1.0", "end").splitlines() if n.strip()]
        data = {k: v for k, v in self.calib.items() if v}
        if names:
            data["friend_names"] = names
        calibration.save(data)
        print(f"[标定] 已保存到 {calibration.CALIB_FILE}")

    # ---------------- 开始/停止 ----------------
    def _start(self):
        names = [n.strip() for n in self.names_text.get("1.0", "end").splitlines() if n.strip()]
        if not names:
            messagebox.showwarning("缺少好友名", "请至少输入一个好友名。")
            return
        try:
            threshold = float(self.thr_var.get())
            assert 0 < threshold <= 1
        except Exception:
            messagebox.showwarning("阈值无效", "匹配阈值应为 0~1 之间的小数，如 0.80。")
            return
        try:
            rounds = int(self.rounds_var.get())
        except Exception:
            rounds = 1

        warns = preflight()
        for w in warns:
            print(f"[自检警告] {w}")
        if warns:
            if not messagebox.askyesno("尚未标定完整",
                                       "检测到未完成的标定/模板（详见日志）。\n仍要开始吗？"):
                return

        cfg.THRESHOLD = threshold
        cfg.FRIEND_NAMES = names
        state.reset()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.worker = threading.Thread(target=self._run, args=(names, rounds), daemon=True)
        self.worker.start()

    def _stop(self):
        state.request_stop()
        print("[app] 已请求停止，等待当前动作结束……")
        self.stop_btn.configure(state="disabled")

    def _hotkey_stop(self):
        """全局停止热键回调（来自键盘线程）。"""
        state.request_stop()
        self.root.after(0, lambda: (print(f"[热键] {cfg.STOP_HOTKEY} 已触发停止"),
                                    self.stop_btn.configure(state="disabled")))

    def _run(self, names, rounds):
        try:
            win = GameWindow()
            win.locate()
            win.focus()
            time.sleep(0.6)
            print(f"[app] 开始，目标好友：{names}，轮数：{rounds or '无限'}")
            n = 0
            while not state.stop_event.is_set():
                ok = join_gold_road(win, names)
                if not ok:
                    print("[app] 本轮进图失败，停止。检查模板/坐标标定。")
                    break
                n += 1
                print(f"[app] === 第 {n} 次进图成功，开始刷图 ===")
                farm_round(win)
                if rounds and n >= rounds:
                    print("[app] 达到设定轮数，结束。")
                    break
                state.check()
        except state.Stopped:
            print("[app] 已停止。")
        except Exception as e:
            print(f"[app] 出错：{type(e).__name__}: {e}")
        finally:
            self.root.after(0, self._on_worker_done)

    def _on_worker_done(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")

    def _on_close(self):
        state.request_stop()
        self._rec_on = False
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        try:
            mouse.unhook_all()
        except Exception:
            pass
        sys.stdout = sys.__stdout__
        sys.stderr = sys.__stderr__
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # 打包成 --windowed 后没有控制台，崩溃信息写到程序目录的 error.log
        import traceback
        try:
            with open(os.path.join(cfg.BASE_DIR, "error.log"), "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except Exception:
            pass
        raise
