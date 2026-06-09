# -*- coding: utf-8 -*-
"""标定结果的读写：坐标存到 calib.json，启动时由 config.py 自动加载。"""
import os
import sys
import json


def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CALIB_FILE = os.path.join(_base_dir(), "calib.json")


def load():
    if os.path.exists(CALIB_FILE):
        try:
            with open(CALIB_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save(data):
    with open(CALIB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
