# -*- coding: utf-8 -*-
"""客户端 - 接收服务端发来的键鼠事件并模拟输入"""

import socket
import threading
import sys
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Controller as KeyboardController

# 添加项目根目录
sys.path.insert(0, ".")

from src.protocol import encode_message, read_message, MSG_MOUSE_MOVE, MSG_MOUSE_CLICK, MSG_MOUSE_SCROLL
from src.protocol import MSG_KEY_PRESS, MSG_KEY_RELEASE, MSG_CLIPBOARD, MSG_PING, MSG_PONG


# 虚拟键码到 pynput Key 的映射（常见键）
VK_TO_KEY = {
    0x10: Key.shift,
    0x11: Key.ctrl,
    0x12: Key.alt,
    0x1B: Key.esc,
    0x0D: Key.enter,
    0x09: Key.tab,
    0x08: Key.backspace,
    0x20: " ",  # space
    0x21: Key.page_up,
    0x22: Key.page_down,
    0x23: Key.end,
    0x24: Key.home,
    0x25: Key.left,
    0x26: Key.up,
    0x27: Key.right,
    0x28: Key.down,
    0x2D: Key.insert,
    0x2E: Key.delete,
}


def vk_to_key(vk: int) -> Key | str | None:
    """将虚拟键码转换为 pynput 的 Key 或字符"""
    if vk in VK_TO_KEY:
        return VK_TO_KEY[vk]
    # 可打印字符 0x20-0x7E
    if 0x20 <= vk <= 0x7E:
        return chr(vk)
    # 功能键 F1-F12
    if 0x70 <= vk <= 0x7B:
        return getattr(Key, f"f{vk - 0x6F}")
    return None


class KVMClient:
    def __init__(self, host: str, port: int = 24800):
        self.host = host
        self.port = port
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self._running = False
        self._sock = None

    def _handle_message(self, msg_type: str, payload: dict):
        """处理收到的消息"""
        try:
            if msg_type == MSG_MOUSE_MOVE:
                dx = payload.get("dx", 0)
                dy = payload.get("dy", 0)
                self.mouse.move(dx, dy)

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
                dx = payload.get("dx", 0)
                dy = payload.get("dy", 0)
                self.mouse.scroll(dx, dy)

            elif msg_type == MSG_KEY_PRESS:
                vk = payload.get("vk")
                char = payload.get("char")
                # 优先使用 char（保留大小写等），否则用 vk
                key = None
                if char is not None and len(str(char)) == 1:
                    key = char
                elif vk is not None:
                    key = vk_to_key(vk)
                if key is not None:
                    self.keyboard.press(key)

            elif msg_type == MSG_KEY_RELEASE:
                vk = payload.get("vk")
                char = payload.get("char")
                key = None
                if char is not None and len(str(char)) == 1:
                    key = char
                elif vk is not None:
                    key = vk_to_key(vk)
                if key is not None:
                    self.keyboard.release(key)

            elif msg_type == MSG_CLIPBOARD:
                try:
                    import pyperclip
                    pyperclip.copy(payload.get("text", ""))
                except ImportError:
                    pass

            elif msg_type == MSG_PING:
                if self._sock:
                    self._sock.sendall(encode_message(MSG_PONG, {}))
        except Exception as e:
            print(f"[Client] 处理消息错误: {e}")

    def _recv_loop(self):
        """接收消息循环"""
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
        """连接到服务端"""
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.connect((self.host, self.port))
            self._running = True
            t = threading.Thread(target=self._recv_loop, daemon=True)
            t.start()
            print(f"[Client] 已连接到 {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"[Client] 连接失败: {e}")
            return False

    def stop(self):
        """停止客户端"""
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
