# -*- coding: utf-8 -*-
"""键鼠共享协议 - 基于 JSON 的消息格式"""

import json
import struct


# 消息类型
MSG_MOUSE_MOVE = "mouse_move"
MSG_MOUSE_CLICK = "mouse_click"
MSG_MOUSE_SCROLL = "mouse_scroll"
MSG_MOUSE_POSITION = "mouse_position"  # 客户端上报鼠标位置（用于扩展屏边缘检测）
MSG_WARP_MOUSE = "warp_mouse"  # 服务端指令：客户端将鼠标移动到指定位置
MSG_KEY_PRESS = "key_press"
MSG_KEY_RELEASE = "key_release"
MSG_CLIPBOARD = "clipboard"
MSG_SCREEN_INFO = "screen_info"  # 屏幕尺寸信息交换
MSG_PING = "ping"
MSG_PONG = "pong"
MSG_HELLO = "hello"


def encode_message(msg_type: str, payload: dict) -> bytes:
    """将消息编码为: 4字节长度(网络字节序) + JSON 负载"""
    body = json.dumps({"type": msg_type, **payload}, ensure_ascii=False).encode("utf-8")
    return struct.pack(">I", len(body)) + body


def decode_message(data: bytes) -> tuple[str, dict] | None:
    """解码消息，返回 (type, payload) 或 None"""
    try:
        obj = json.loads(data.decode("utf-8"))
        msg_type = obj.pop("type", None)
        if msg_type:
            return msg_type, obj
    except (json.JSONDecodeError, UnicodeDecodeError):
        pass
    return None


def read_message(stream) -> tuple[str, dict] | None:
    """从流中读取一条完整消息"""
    header = stream.read(4)
    if len(header) < 4:
        return None
    length = struct.unpack(">I", header)[0]
    if length > 1024 * 1024:
        return None
    body = stream.read(length)
    if len(body) < length:
        return None
    return decode_message(body)
