# DDC/CI 显示器控制上位机

通过 Windows DDC/CI 协议，经 HDMI / DP / DVI / VGA 线缆直接控制显示器硬件参数的桌面工具。

---

## 运行环境要求

| 项目 | Windows | Linux |
|------|---------|-------|
| **操作系统** | Windows 10 / 11 | 主流发行版 (Ubuntu/Debian/Fedora/Arch…) |
| **Python** | 3.8+ | 3.8+ |
| **额外依赖** | 无（`dxva2.dll` 系统自带） | 需安装 [`ddcutil`](https://www.ddcutil.com/) |
| **连接方式** | HDMI / DP / DVI / VGA | HDMI / DP / DVI / VGA |
| **显示器** | 需支持并开启 DDC/CI | 需支持并开启 DDC/CI |

### 用到的 Python 内置库

| 库 | 用途 |
|----|------|
| `tkinter` | GUI 界面（Python 自带） |
| `ctypes` | (Windows) 调用 `dxva2.dll` 和 `user32.dll` 原生 API |
| `subprocess` | (Linux) 调用 `ddcutil` 命令行工具 |
| `dataclasses` | 数据结构定义 |

> **不需要 pip install 任何东西**。只要你的 Python 安装时勾选了 tkinter（默认勾选），就能直接运行。

---

## 快速开始

### Windows

```bash
python main.py
```

### Linux

```bash
# 1. 安装 ddcutil
sudo apt install ddcutil        # Debian/Ubuntu
sudo dnf install ddcutil        # Fedora
sudo pacman -S ddcutil          # Arch

# 2. 加载 i2c-dev 内核模块
sudo modprobe i2c-dev

# 3. 授予当前用户 i2c 权限（免 sudo 运行）
sudo usermod -aG i2c $USER
# 注销并重新登录使组权限生效

# 4. 运行
python3 main.py
```

如果提示 `No module named 'tkinter'`，说明安装 Python 时未勾选 tcl/tk 组件，重新安装 Python 并勾选即可。

---

## 功能一览

| 标签页 | 功能 |
|--------|------|
| **常用控制** | 亮度 / 对比度 / 音量 / 锐度 滑块调节；亮度快捷预设 (0%~100%) |
| **输入/电源** | 输入源切换 (HDMI/DP/VGA...)；电源模式；显示模式；OSD 控制；恢复出厂设置 |
| **颜色设置** | 颜色预设 (sRGB / 色温)；RGB 增益独立调节；伽马值选择 |
| **高级** | 原始 VCP 码读写；全功能扫描；显示器能力字符串 (Capabilities) 查询 |
| **日志** | 所有操作的详细日志记录 |

---

## 工作原理

```
┌──────────┐    DDC/CI (I2C)    ┌──────────┐
│  本程序   │ ←──────────────→ │  显示器   │
│          │   HDMI/DP/VGA     │          │
│ 底层驱动  │   物理线缆        │ MCU 固件  │
└──────────┘                   └──────────┘
```

| 平台 | 底层通信 |
|------|---------|
| **Windows** | `dxva2.dll` → `GetVCPFeatureAndVCPFeatureReply` / `SetVCPFeature` |
| **Linux** | `ddcutil` → `/dev/i2c-*` 设备 |

VCP 码定义遵循 VESA MCCS (Monitor Control Command Set) 标准。

---

## 文件结构

```
CCI/
├── main.py              # GUI 主程序 (tkinter)
├── ddcci.py             # DDC/CI 后端 (跨平台: Windows dxva2 / Linux ddcutil)
├── requirements.txt     # 无第三方依赖
├── README.md            # 本文件
├── dist/                # 打包输出
│   └── DDC-CI-Monitor-Control.exe
└── scripts/             # 一键部署脚本
    ├── deploy-windows.ps1   # Windows: 检查环境 + 打包 exe
    └── deploy-linux.sh      # Linux: 安装 ddcutil + 配置权限
```

---

## 一键部署

### Windows

```powershell
# 在项目根目录执行
powershell -ExecutionPolicy Bypass -File scripts\deploy-windows.ps1
```

脚本会自动：检查 Python → 检查 tkinter → 创建虚拟环境 → 安装 PyInstaller → 打包 exe → 清理临时文件

生成的 `dist\DDC-CI-Monitor-Control.exe` 可以直接分发，**无需安装 Python**。

### Linux

```bash
chmod +x scripts/deploy-linux.sh
./scripts/deploy-linux.sh
```

脚本会自动：检查 Python → 检查 tkinter → 安装 ddcutil → 加载 i2c-dev → 配置用户权限 → 创建虚拟环境

---

## 常见问题

### 支持哪些平台？

| 平台 | 支持 | 底层方式 |
|------|------|---------|
| **Windows 10/11** | ✅ | `dxva2.dll` (系统自带) |
| **Linux** | ✅ | `ddcutil` (需安装) |
| **macOS** | ❌ 暂不支持 | 需要 `CoreDisplay` / `IOKit` |

程序运行时会自动检测操作系统并使用对应后端。

### 笔记本电脑能用吗？

| 场景 | 能否使用 | 说明 |
|------|---------|------|
| 台式机 + 外接显示器 | ✅ 可以 | 标准使用场景 |
| 笔记本 + 外接显示器 | ✅ 外接的可以 | 通过 HDMI/DP/USB-C 连接的外接屏幕支持 DDC/CI |
| 笔记本自带屏幕 | ❌ 不支持 | 内屏使用 eDP/LVDS 接口，亮度由 ACPI/WMI 控制（即 Fn+亮度键） |

### 检测不到显示器？

1. 确认是 **物理线缆连接**（远程桌面 / 虚拟显示器不支持）
2. 进入显示器 OSD 菜单，找到 **DDC/CI** 选项并开启
3. 部分廉价显示器可能不支持 DDC/CI 协议
4. USB-C 转 HDMI 等转接器可能不转发 DDC/CI 信号

### 某些功能设置失败？

不同品牌和型号的显示器支持的 VCP 功能码不同。可以在 **高级** 标签页点击"扫描所有已知 VCP 功能"查看你的显示器实际支持哪些功能。

---

## 参考资料

- [知乎: 显示器的隐藏功能 — DDC/CI](https://zhuanlan.zhihu.com/p/675252300)
- [ddcutil 文档](https://www.ddcutil.com/)
- [VESA MCCS 标准](https://vesa.org/)
