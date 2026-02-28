# -*- coding: utf-8 -*-
"""客户端 - 接收服务端键鼠事件并模拟，上报鼠标位置用于扩展屏切换"""

import socket
import threading
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Controller as KeyboardController

from .protocol import (
    encode_message, read_message,
    MSG_MOUSE_MOVE, MSG_MOUSE_CLICK, MSG_MOUSE_SCROLL,
    MSG_KEY_PRESS, MSG_KEY_RELEASE,
    MSG_WARP_MOUSE, MSG_SCREEN_INFO, MSG_MOUSE_POSITION, MSG_PING, MSG_PONG,
)
from .screen import get_screen_size


EDGE_THRESHOLD = 8

VK_TO_KEY = {
    0x10: Key.shift, 0x11: Key.ctrl, 0x12: Key.alt,
    0x1B: Key.esc, 0x0D: Key.enter, 0x09: Key.tab,
    0x08: Key.backspace, 0x20: " ",
    0x21: Key.page_up, 0x22: Key.page_down, 0x23: Key.end, 0x24: Key.home,
    0x25: Key.left, 0x26: Key.up, 0x27: Key.right, 0x28: Key.down,
    0x2D: Key.insert, 0x2E: Key.delete,
}


def vk_to_key(vk: int) -> Key | str | None:
    if vk in VK_TO_KEY:
        return VK_TO_KEY[vk]
    if 0x20 <= vk <= 0x7E:
        return chr(vk)
    if 0x70 <= vk <= 0x7B:
        return getattr(Key, f"f{vk - 0x6F}", None)
    return None


class KVMClient:
    def __init__(self, host: str, port: int = 24800):
        self.host = host
        self.port = port
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self._running = False
        self._sock = None

    def _send(self, data: bytes):
        if self._sock:
            try:
                self._sock.sendall(data)
            except Exception:
                pass

    def _handle_message(self, msg_type: str, payload: dict):
        try:
            if msg_type == MSG_MOUSE_MOVE:
                dx, dy = payload.get("dx", 0), payload.get("dy", 0)
                self.mouse.move(dx, dy)
                # 上报位置（用于扩展屏左边缘检测）
                x, y = self.mouse.position
                if x < EDGE_THRESHOLD:
                    self._send(encode_message(MSG_MOUSE_POSITION, {"x": x, "y": y}))

            elif msg_type == MSG_MOUSE_CLICK:
                x, y = payload.get("x", 0), payload.get("y", 0)
                button_str = payload.get("button", "left")
                pressed = payload.get("pressed", True)
                button = getattr(Button, button_str, Button.left)
                self.mouse.position = (x, y)
                if pressed:
                    self.mouse.press(button)
                else:
                    self.mouse.release(button)

            elif msg_type == MSG_MOUSE_SCROLL:
                self.mouse.scroll(payload.get("dx", 0), payload.get("dy", 0))

            elif msg_type == MSG_WARP_MOUSE:
                x, y = payload.get("x", 0), payload.get("y", 0)
                self.mouse.position = (x, y)
                self._send(encode_message(MSG_MOUSE_POSITION, {"x": x, "y": y}))

            elif msg_type == MSG_KEY_PRESS:
                vk, char = payload.get("vk"), payload.get("char")
                key = char if (char and len(str(char)) == 1) else vk_to_key(vk) if vk is not None else None
                if key is not None:
                    self.keyboard.press(key)

            elif msg_type == MSG_KEY_RELEASE:
                vk, char = payload.get("vk"), payload.get("char")
                key = char if (char and len(str(char)) == 1) else vk_to_key(vk) if vk is not None else None
                if key is not None:
                    self.keyboard.release(key)

            elif msg_type == MSG_SCREEN_INFO:
                # 服务端发来屏幕信息，客户端回复自己的
                pass

            elif msg_type == MSG_PING:
                self._send(encode_message(MSG_PONG, {}))
        except Exception as e:
            print(f"[Client] 处理消息错误: {e}")

    def _recv_loop(self):
        stream = self._sock.makefile("rb")
        while self._running and self._sock:
            try:
                result = read_message(stream)
                if result is None:
                    break
                msg_type, payload = result
                self._handle_message(msg_type, payload)
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                break
            except Exception as e:
                print(f"[Client] 接收错误: {e}")
                break

    def connect(self) -> bool:
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.connect((self.host, self.port))
            self._running = True
            # 发送客户端屏幕信息
            w, h = get_screen_size()
            self._send(encode_message(MSG_SCREEN_INFO, {"width": w, "height": h}))
            t = threading.Thread(target=self._recv_loop, daemon=True)
            t.start()
            print(f"[Client] 已连接到 {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"[Client] 连接失败: {e}")
            return False

    def stop(self):
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
