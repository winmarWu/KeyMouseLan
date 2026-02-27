# KeyMouseLan

轻量级局域网键鼠共享软件，类似 [Barrier](https://github.com/debauchee/barrier)。使用同一套键盘和鼠标控制同一局域网内的两台电脑。

## 功能

- 键盘、鼠标输入共享
- 鼠标相对移动、点击、滚轮
- 键盘按键（含修饰键、功能键）
- 热键切换：`Ctrl+Alt+S` 切换是否将输入转发到客户端（服务端可临时切回仅控制本机）

## 环境要求

- Python 3.8+
- Windows（已测试）/ Linux / macOS（pynput 支持）

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 1. 服务端（连接键盘鼠标的电脑）

在**有物理键盘和鼠标**的那台电脑上运行：

```bash
python main.py server
```

默认监听端口 `24800`，可用 `-p` 指定：

```bash
python main.py server -p 24800
```

### 2. 客户端（被控制的电脑）

在**要被远程控制**的那台电脑上运行：

```bash
python main.py client <服务端IP地址>
```

例如服务端 IP 为 `192.168.1.100`：

```bash
python main.py client 192.168.1.100
```

也可指定端口：

```bash
python main.py client 192.168.1.100 -p 24800
```

### 3. 热键

- **Ctrl+Alt+S**：在服务端切换“是否转发到客户端”。关闭转发时，键鼠仅控制本机；开启时，键鼠同时控制本机和客户端。

## 网络说明

- 两台电脑需在同一局域网内
- 需确保防火墙允许 `24800` 端口 TCP 通信
- 查看本机 IP：`ipconfig`（Windows）或 `ifconfig`（Linux/macOS）

## 注意事项

1. **管理员权限**：在 Windows 上，若需控制以管理员身份运行的程序，请以管理员身份运行本程序
2. **安全**：仅在可信局域网内使用，不要暴露到公网
3. **单客户端**：当前版本服务端同时仅支持一个客户端连接

## 目录结构

```
KeyMouseLan/
├── main.py          # 主入口
├── requirements.txt # 依赖
├── README.md        # 说明
├── 开发文档.md       # 开发说明
└── src/
    ├── __init__.py
    ├── protocol.py  # 通信协议
    ├── server.py    # 服务端
    └── client.py    # 客户端
```

## 许可证

MIT
