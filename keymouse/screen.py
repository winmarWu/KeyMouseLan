# -*- coding: utf-8 -*-
"""获取屏幕尺寸 - 跨平台"""

import sys


def get_screen_size() -> tuple[int, int]:
    """获取主屏幕宽高 (width, height)"""
    if sys.platform == "win32":
        try:
            import ctypes
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
            width = ctypes.windll.user32.GetSystemMetrics(0)
            height = ctypes.windll.user32.GetSystemMetrics(1)
            return width, height
        except Exception:
            pass
    # 回退：使用 tkinter（标准库）
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        width = root.winfo_screenwidth()
        height = root.winfo_screenheight()
        root.destroy()
        return width, height
    except Exception:
        return 1920, 1080  # 默认值
