# -*- coding: utf-8 -*-
"""服务端 - 捕获键鼠输入，按扩展屏模式转发"""

import socket
import threading
from dataclasses import dataclass
from pynput.mouse import Button, Listener as MouseListener, Controller as MouseController
from pynput.keyboard import Key, Listener as KeyboardListener

from .protocol import (
    encode_message, read_message,
    MSG_MOUSE_MOVE, MSG_MOUSE_CLICK, MSG_MOUSE_SCROLL,
    MSG_KEY_PRESS, MSG_KEY_RELEASE,
    MSG_MOUSE_POSITION, MSG_WARP_MOUSE, MSG_SCREEN_INFO,
)
from .screen import get_screen_size


EDGE_THRESHOLD = 8  # 边缘检测像素阈值


def key_to_vk(key) -> int | None:
    if hasattr(key, "vk") and key.vk is not None:
        return key.vk
    mapping = {
        Key.space: 0x20, Key.enter: 0x0D, Key.tab: 0x09,
        Key.backspace: 0x08, Key.esc: 0x1B, Key.shift: 0x10,
        Key.ctrl: 0x11, Key.alt: 0x12,
    }
    return mapping.get(key)


def key_to_char(key) -> str | None:
    if hasattr(key, "char") and key.char:
        return key.char
    return None


@dataclass
class ClientInfo:
    sock: socket.socket
    addr: tuple
    width: int = 0
    height: int = 0


class KVMServer:
    """扩展屏模式：鼠标在服务端屏内只控制服务端，移出右边缘进入客户端屏只控制客户端"""

    def __init__(self, port: int = 24800):
        self.port = port
        self._clients: list[ClientInfo] = []
        self._client_lock = threading.Lock()
        self._running = False
        self._server_sock = None
        self._pressed_keys: set = set()

        # 扩展屏状态
        self._control_mode: str = "server"  # "server" | "client"
        self._screen_width, self._screen_height = get_screen_size()
        self._mouse_controller = MouseController()
        self._last_mouse = (0, 0)

        # 监听器（键盘需根据 mode 切换 suppress）
        self._mouse_listener: MouseListener | None = None
        self._key_listener: KeyboardListener | None = None

    def _get_client(self) -> ClientInfo | None:
        with self._client_lock:
            return self._clients[0] if self._clients else None

    def _send_to_client(self, data: bytes):
        c = self._get_client()
        if c:
            try:
                c.sock.sendall(data)
            except (BrokenPipeError, ConnectionResetError, OSError):
                self._remove_client(c)

    def _remove_client(self, c: ClientInfo):
        with self._client_lock:
            if c in self._clients:
                self._clients.remove(c)
            try:
                c.sock.close()
            except Exception:
                pass

    def _recv_from_client(self, c: ClientInfo):
        """从客户端接收消息（鼠标位置等）"""
        stream = c.sock.makefile("rb")
        while self._running and c.sock:
            try:
                result = read_message(stream)
                if result is None:
                    break
                msg_type, payload = result
                self._handle_client_message(c, msg_type, payload)
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                break
            except Exception as e:
                print(f"[Server] 接收客户端消息错误: {e}")
                break
        self._remove_client(c)

    def _handle_client_message(self, c: ClientInfo, msg_type: str, payload: dict):
        if msg_type == MSG_SCREEN_INFO:
            c.width = payload.get("width", 0)
            c.height = payload.get("height", 0)
        elif msg_type == MSG_MOUSE_POSITION:
            x, y = payload.get("x", 0), payload.get("y", 0)
            # 客户端鼠标在左边缘 → 切回服务端
            if x < EDGE_THRESHOLD and self._control_mode == "client":
                self._switch_to_server(y)

    def _switch_to_client(self, server_y: int):
        """切换到客户端控制，将客户端鼠标移动到左侧对应 y"""
        c = self._get_client()
        if not c:
            return
        if not c.height:
            c.height = self._screen_height  # 未收到则用服务端高度
        # 按比例映射 y
        ratio = c.height / self._screen_height if self._screen_height else 1
        client_y = int(server_y * ratio)
        self._control_mode = "client"
        self._recreate_keyboard_listener(suppress=True)
        self._send_to_client(encode_message(MSG_WARP_MOUSE, {"x": 0, "y": client_y}))
        # 将服务端光标移到角落，避免误触
        self._mouse_controller.position = (0, 0)
        print("[Server] 已切换到客户端屏幕")

    def _switch_to_server(self, client_y: int):
        """切换回服务端控制，将服务端鼠标移到右边缘"""
        c = self._get_client()
        ch = c.height if c and c.height else self._screen_height
        ratio = self._screen_height / ch if ch else 1
        server_y = int(client_y * ratio)
        self._control_mode = "server"
        self._recreate_keyboard_listener(suppress=False)
        self._mouse_controller.position = (self._screen_width - 1, server_y)
        self._last_mouse = (self._screen_width - 1, server_y)
        print("[Server] 已切换回服务端屏幕")

    def _recreate_keyboard_listener(self, suppress: bool):
        if self._key_listener:
            try:
                self._key_listener.stop()
            except Exception:
                pass
        self._key_listener = KeyboardListener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
            suppress=suppress,
        )
        self._key_listener.start()

    def _on_mouse_move(self, x: int, y: int):
        if self._control_mode == "server":
            self._last_mouse = (x, y)
            if x >= self._screen_width - EDGE_THRESHOLD:
                self._switch_to_client(y)
            return

        # client 模式：将服务端光标锁在 (0,0)，(x,y) 即相对移动量
        self._send_to_client(encode_message(MSG_MOUSE_MOVE, {"dx": x, "dy": y}))
        self._mouse_controller.position = (0, 0)

    def _on_mouse_click(self, x: int, y: int, button: Button, pressed: bool):
        if self._control_mode == "server":
            return
        btn = "left" if button == Button.left else "right" if button == Button.right else "middle"
        self._send_to_client(encode_message(MSG_MOUSE_CLICK, {
            "x": x, "y": y, "button": btn, "pressed": pressed
        }))

    def _on_mouse_scroll(self, x: int, y: int, dx: int, dy: int):
        if self._control_mode == "server":
            return
        self._send_to_client(encode_message(MSG_MOUSE_SCROLL, {"dx": dx, "dy": dy}))

    def _key_id(self, key):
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
        if {"ctrl", "alt", "s"}.issubset(self._pressed_keys):
            self._pressed_keys.discard("s")
            self._toggle_mode()

        if self._control_mode == "server":
            return
        vk = key_to_vk(key)
        char = key_to_char(key)
        payload = {}
        if vk is not None:
            payload["vk"] = vk
        if char is not None:
            payload["char"] = char
        if payload:
            self._send_to_client(encode_message(MSG_KEY_PRESS, payload))

    def _on_key_release(self, key):
        kid = self._key_id(key)
        if kid:
            self._pressed_keys.discard(kid)
        if self._control_mode == "server":
            return
        vk = key_to_vk(key)
        char = key_to_char(key)
        payload = {}
        if vk is not None:
            payload["vk"] = vk
        if char is not None:
            payload["char"] = char
        if payload:
            self._send_to_client(encode_message(MSG_KEY_RELEASE, payload))

    def _toggle_mode(self):
        """热键切换：手动在服务端/客户端间切换"""
        if self._control_mode == "server":
            c = self._get_client()
            if c:
                self._switch_to_client(self._screen_height // 2)
        else:
            self._switch_to_server(
                self._get_client().height // 2 if self._get_client() else 0
            )

    def _accept_loop(self):
        while self._running and self._server_sock:
            try:
                sock, addr = self._server_sock.accept()
                info = ClientInfo(sock=sock, addr=addr)
                with self._client_lock:
                    for old in self._clients:
                        try:
                            old.sock.close()
                        except Exception:
                            pass
                    self._clients = [info]
                # 发送服务端屏幕信息
                sock.sendall(encode_message(MSG_SCREEN_INFO, {
                    "width": self._screen_width, "height": self._screen_height
                }))
                # 启动接收线程
                t = threading.Thread(target=self._recv_from_client, args=(info,), daemon=True)
                t.start()
                print(f"[Server] 客户端已连接: {addr}")
            except (OSError, socket.error):
                break

    def start(self):
        self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_sock.bind(("0.0.0.0", self.port))
        self._server_sock.listen(5)
        self._running = True

        t = threading.Thread(target=self._accept_loop, daemon=True)
        t.start()

        self._mouse_listener = MouseListener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
            on_scroll=self._on_mouse_scroll,
        )
        self._mouse_listener.start()
        self._recreate_keyboard_listener(suppress=False)

        print(f"[Server] 已启动，监听端口 {self.port}")
        print(f"[Server] 屏幕尺寸: {self._screen_width}x{self._screen_height}")
        print("[Server] 扩展屏模式：鼠标移出右边缘进入客户端，移回左边缘返回")
        print("[Server] 热键 Ctrl+Alt+S 可手动切换")
        return self._mouse_listener, self._key_listener

    def stop(self):
        self._running = False
        if self._mouse_listener:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass
        if self._key_listener:
            try:
                self._key_listener.stop()
            except Exception:
                pass
        with self._client_lock:
            for c in self._clients:
                try:
                    c.sock.close()
                except Exception:
                    pass
            self._clients.clear()
        if self._server_sock:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None
