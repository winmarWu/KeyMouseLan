# -*- coding: utf-8 -*-
"""KeyMouseLan - 局域网键鼠共享 主入口"""

import sys
import argparse


def main():
    parser = argparse.ArgumentParser(description="KeyMouseLan - 使用一套键鼠控制同一局域网内的两台电脑")
    sub = parser.add_subparsers(dest="mode", help="运行模式")

    # 服务端模式（连接键鼠的那台电脑）
    p_server = sub.add_parser("server", help="服务端模式 - 在有键鼠的电脑上运行")
    p_server.add_argument("-p", "--port", type=int, default=24800, help="监听端口 (默认: 24800)")
    p_server.set_defaults(func=run_server)

    # 客户端模式（被控制的电脑）
    p_client = sub.add_parser("client", help="客户端模式 - 在被控制的电脑上运行")
    p_client.add_argument("host", help="服务端 IP 地址")
    p_client.add_argument("-p", "--port", type=int, default=24800, help="服务端端口 (默认: 24800)")
    p_client.set_defaults(func=run_client)

    args = parser.parse_args()
    if args.mode is None:
        parser.print_help()
        print("\n示例:")
        print("  服务端(有键鼠的电脑): python main.py server")
        print("  客户端(被控制的电脑): python main.py client 192.168.1.100")
        return 0

    return args.func(args)


def run_server(args):
    """启动服务端"""
    from src.server import KVMServer

    server = KVMServer(port=args.port)
    mouse_listener, key_listener = server.start()
    try:
        print("按 Ctrl+C 停止服务")
        mouse_listener.join()
        key_listener.join()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
    return 0


def run_client(args):
    """启动客户端"""
    from src.client import KVMClient

    client = KVMClient(host=args.host, port=args.port)
    if not client.connect():
        return 1
    try:
        print("按 Ctrl+C 断开连接")
        while True:
            import time
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        client.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
