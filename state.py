# -*- coding: utf-8 -*-
"""运行期共享状态：用于从 GUI 线程通知工作线程停止。"""
import threading

stop_event = threading.Event()


class Stopped(Exception):
    """被用户请求停止时抛出，由 GUI 工作线程捕获。"""


def check():
    """在关键步骤之间调用；若已请求停止则抛出 Stopped。"""
    if stop_event.is_set():
        raise Stopped()


def reset():
    stop_event.clear()


def request_stop():
    stop_event.set()
