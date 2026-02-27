# -*- coding: utf-8 -*-
"""服务端 - 捕获键鼠输入并转发给客户端"""

import socket
import threading
import sys
from pynput.mouse import Button, Listener as MouseListener
from pynput.keyboard import Key, Listener as KeyboardListener

sys.path.insert(0, ".")

from src.protocol import encode_message, MSG_MOUSE_MOVE, MSG_MOUSE_CLICK, MSG_MOUSE_SCROLL
from src.protocol import MSG_KEY_PRESS, MSG_KEY_RELEASE, MSG_CLIPBOARD


def key_to_vk(key) -> int | None:
    """将 pynput Key 转为虚拟键码"""
    if hasattr(key, "vk") and key.vk is not None:
        return key.vk
    mapping = {
        Key.space: 0x20,
        Key.enter: 0x0D,
        Key.tab: 0x09,
        Key.backspace: 0x08,
        Key.esc: 0x1B,
        Key.shift: 0x10,
        Key.ctrl: 0x11,
        Key.alt: 0x12,
    }
    return mapping.get(key)


def key_to_char(key) -> str | None:
    """获取可打印字符"""
    if hasattr(key, "char") and key.char:
        return key.char
    return None


def _is_modifier(key) -> bool:
    """是否为修饰键"""
    return key in (
        Key.ctrl, Key.ctrl_l, Key.ctrl_r,
        Key.alt, Key.alt_l, Key.alt_r,
        Key.shift, Key.shift_l, Key.shift_r,
    )


class KVMServer:
    def __init__(self, port: int = 24800):
        self.port = port
        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._running = False
        self._server_sock = None
        self._forward_enabled = True  # 是否转发到客户端（可用热键切换）
        self._pressed_keys: set = set()  # 当前按下的键（用于热键检测）

    def _broadcast(self, data: bytes):
        """向所有已连接客户端广播"""
        with self._lock:
            dead = []
            for sock in self._clients:
                try:
                    sock.sendall(data)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    dead.append(sock)
            for sock in dead:
                self._clients.remove(sock)
                try:
                    sock.close()
                except Exception:
                    pass

    def _on_mouse_move(self, x: int, y: int):
        if not self._forward_enabled:
            return
        # 发送相对移动（客户端用 move(dx,dy) 模拟）
        # 为简化，我们记录上次位置计算 delta
        if not hasattr(self, "_last_mouse"):
            self._last_mouse = (x, y)
        lx, ly = self._last_mouse
        self._last_mouse = (x, y)
        dx, dy = x - lx, y - ly
        if dx != 0 or dy != 0:
            self._broadcast(encode_message(MSG_MOUSE_MOVE, {"dx": dx, "dy": dy}))

    def _on_mouse_click(self, x: int, y: int, button: Button, pressed: bool):
        if not self._forward_enabled:
            return
        btn = "left" if button == Button.left else "right" if button == Button.right else "middle"
        self._broadcast(encode_message(MSG_MOUSE_CLICK, {
            "x": x, "y": y, "button": btn, "pressed": pressed
        }))

    def _on_mouse_scroll(self, x: int, y: int, dx: int, dy: int):
        if not self._forward_enabled:
            return
        self._broadcast(encode_message(MSG_MOUSE_SCROLL, {"dx": dx, "dy": dy}))

    def _key_id(self, key):
        """获取用于集合比较的键标识"""
        if key in (Key.ctrl, Key.ctrl_l, Key.ctrl_r):
            return "ctrl"
        if key in (Key.alt, Key.alt_l, Key.alt_r):
            return "alt"
        if hasattr(key, "char") and key.char:
            return key.char.lower()
        return str(key) if key else None

    def _on_key_press(self, key):
        kid = self._key_id(key)
        if kid:
            self._pressed_keys.add(kid)
        # 热键 Ctrl+Alt+S 切换转发
        if {"ctrl", "alt", "s"}.issubset(self._pressed_keys):
            self.toggle_forward()
            self._pressed_keys.discard("s")  # 避免重复触发

        if not self._forward_enabled:
            return
        vk = key_to_vk(key)
        char = key_to_char(key)
        payload = {}
        if vk is not None:
            payload["vk"] = vk
        if char is not None:
            payload["char"] = char
        if payload:
            self._broadcast(encode_message(MSG_KEY_PRESS, payload))

    def _on_key_release(self, key):
        kid = self._key_id(key)
        if kid:
            self._pressed_keys.discard(kid)

        if not self._forward_enabled:
            return
        vk = key_to_vk(key)
        char = key_to_char(key)
        payload = {}
        if vk is not None:
            payload["vk"] = vk
        if char is not None:
            payload["char"] = char
        if payload:
            self._broadcast(encode_message(MSG_KEY_RELEASE, payload))

    def toggle_forward(self):
        """切换是否转发到客户端"""
        self._forward_enabled = not self._forward_enabled
        status = "已开启" if self._forward_enabled else "已关闭"
        print(f"[Server] 键鼠转发 {status}")
        return self._forward_enabled

    def _accept_loop(self):
        """接受客户端连接"""
        while self._running and self._server_sock:
            try:
                sock, addr = self._server_sock.accept()
                with self._lock:
                    self._clients.append(sock)
                print(f"[Server] 客户端已连接: {addr}")
            except (OSError, socket.error):
                break

    def start(self):
        """启动服务端"""
        self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_sock.bind(("0.0.0.0", self.port))
        self._server_sock.listen(5)
        self._running = True

        t = threading.Thread(target=self._accept_loop, daemon=True)
        t.start()

        # 启动键鼠监听
        mouse_listener = MouseListener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
            on_scroll=self._on_mouse_scroll,
        )
        key_listener = KeyboardListener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        mouse_listener.start()
        key_listener.start()

        print(f"[Server] 服务端已启动，监听端口 {self.port}")
        print("[Server] 等待客户端连接... (Ctrl+Alt+S 切换是否转发到客户端)")
        return mouse_listener, key_listener

    def stop(self):
        """停止服务端"""
        self._running = False
        with self._lock:
            for sock in self._clients:
                try:
                    sock.close()
                except Exception:
                    pass
            self._clients.clear()
        if self._server_sock:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None
