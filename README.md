# KeyMouseLan

轻量级局域网键鼠共享软件，类似 [Barrier](https://github.com/debauchee/barrier)。使用同一套键盘和鼠标控制同一局域网内的两台电脑。

## 功能

- **扩展屏模式**：就像多显示器布局，鼠标在服务端屏幕时只控制服务端，移出右边缘进入客户端屏幕时只控制客户端；在客户端屏幕将鼠标移出左边缘则切回服务端
- 键盘、鼠标输入共享（移动、点击、滚轮）
- 热键 `Ctrl+Alt+S`：手动在服务端/客户端屏幕间切换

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

### 2. 客户端（被控制的电脑）

在**要被远程控制**的那台电脑上运行：

```bash
python main.py client <服务端IP地址>
```

例如服务端 IP 为 `10.94.175.172`：

```bash
python main.py client 10.94.175.172
```

### 3. 扩展屏操作

- 服务端屏幕在左，客户端屏幕在右
- 鼠标移出服务端屏幕**右边缘** → 进入客户端，键鼠仅控制客户端
- 鼠标移出客户端屏幕**左边缘** → 返回服务端，键鼠仅控制服务端
- 热键 **Ctrl+Alt+S** 可随时手动切换

## 网络说明

- 两台电脑需在同一局域网内
- 需确保防火墙允许 `24800` 端口 TCP 通信

## 目录结构

```
KeyMouseLan/
├── main.py           # 主入口
├── pyproject.toml    # 项目配置
├── requirements.txt
├── README.md
└── keymouse/         # 主包
    ├── __init__.py
    ├── cli.py        # 命令行入口
    ├── protocol.py   # 通信协议
    ├── screen.py     # 屏幕尺寸
    ├── server.py     # 服务端
    └── client.py     # 客户端
```

## 许可证

MIT
