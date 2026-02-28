# -*- coding: utf-8 -*-
"""命令行入口"""

import sys
import signal
import time


def run_server(args):
    from .server import KVMServer

    server = KVMServer(port=args.port)
    mouse_listener, key_listener = server.start()

    def shutdown(signum=None, frame=None):
        print("\n[Server] 正在退出...")
        server.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    print("按 Ctrl+C 停止服务")
    while True:
        time.sleep(1)


def run_client(args):
    from .client import KVMClient

    client = KVMClient(host=args.host, port=args.port)
    if not client.connect():
        return 1

    def shutdown(signum=None, frame=None):
        print("\n[Client] 正在断开...")
        client.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    print("按 Ctrl+C 断开连接")
    while True:
        time.sleep(1)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="KeyMouseLan - 使用一套键鼠控制同一局域网内的两台电脑（扩展屏模式）")
    sub = parser.add_subparsers(dest="mode", help="运行模式")

    p_server = sub.add_parser("server", help="服务端 - 在有键鼠的电脑上运行")
    p_server.add_argument("-p", "--port", type=int, default=24800, help="监听端口")
    p_server.set_defaults(func=run_server)

    p_client = sub.add_parser("client", help="客户端 - 在被控制的电脑上运行")
    p_client.add_argument("host", help="服务端 IP 地址")
    p_client.add_argument("-p", "--port", type=int, default=24800, help="服务端端口")
    p_client.set_defaults(func=run_client)

    args = parser.parse_args()
    if args.mode is None:
        parser.print_help()
        print("\n示例:")
        print("  服务端: python main.py server")
        print("  客户端: python main.py client 10.94.175.172")
        return 0

    return args.func(args)
