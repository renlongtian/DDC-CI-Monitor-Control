#!/usr/bin/env bash
# DDC/CI Monitor Control - Linux 一键部署脚本
# 用法: chmod +x scripts/deploy-linux.sh && ./scripts/deploy-linux.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m'

echo ""
echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}  DDC/CI Monitor Control - Linux 部署${NC}"
echo -e "${CYAN}========================================${NC}"
echo ""

# ── 1. 检查 Python ──
echo -e "${YELLOW}[1/6] 检查 Python...${NC}"
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        ver=$("$cmd" --version 2>&1)
        if echo "$ver" | grep -qP "Python 3\.([89]|[1-9]\d)"; then
            PYTHON="$cmd"
            echo -e "  ${GREEN}✅ 找到 $ver${NC}"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo -e "  ${RED}❌ 未找到 Python 3.8+${NC}"
    echo "     请安装: sudo apt install python3 python3-venv python3-tk"
    exit 1
fi

# ── 2. 检查 tkinter ──
echo -e "${YELLOW}[2/6] 检查 tkinter...${NC}"
if $PYTHON -c "import tkinter" 2>/dev/null; then
    echo -e "  ${GREEN}✅ tkinter 可用${NC}"
else
    echo -e "  ${RED}❌ tkinter 未安装${NC}"
    echo "     安装方法:"
    echo "       Debian/Ubuntu: sudo apt install python3-tk"
    echo "       Fedora:        sudo dnf install python3-tkinter"
    echo "       Arch:          sudo pacman -S tk"
    exit 1
fi

# ── 3. 安装 ddcutil ──
echo -e "${YELLOW}[3/6] 检查 ddcutil...${NC}"
if command -v ddcutil &>/dev/null; then
    ddcver=$(ddcutil --version 2>&1 | head -1)
    echo -e "  ${GREEN}✅ $ddcver${NC}"
else
    echo -e "  ${YELLOW}⚠ ddcutil 未安装，正在安装...${NC}"
    if command -v apt &>/dev/null; then
        sudo apt install -y ddcutil
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y ddcutil
    elif command -v pacman &>/dev/null; then
        sudo pacman -S --noconfirm ddcutil
    else
        echo -e "  ${RED}❌ 无法自动安装 ddcutil，请手动安装${NC}"
        echo "     参考: https://www.ddcutil.com/install/"
        exit 1
    fi
    echo -e "  ${GREEN}✅ ddcutil 已安装${NC}"
fi

# ── 4. 加载 i2c-dev 内核模块 ──
echo -e "${YELLOW}[4/6] 配置 i2c-dev...${NC}"
if lsmod | grep -q i2c_dev; then
    echo -e "  ${GREEN}✅ i2c-dev 模块已加载${NC}"
else
    echo "  加载 i2c-dev 内核模块..."
    sudo modprobe i2c-dev
    echo -e "  ${GREEN}✅ i2c-dev 模块已加载${NC}"
fi

# 持久化：开机自动加载
if [ -d /etc/modules-load.d ]; then
    if ! grep -qx "i2c-dev" /etc/modules-load.d/*.conf 2>/dev/null; then
        echo "i2c-dev" | sudo tee /etc/modules-load.d/i2c-dev.conf >/dev/null
        echo -e "  ${GREEN}✅ 已配置开机自动加载 i2c-dev${NC}"
    fi
fi

# ── 5. 配置用户权限 ──
echo -e "${YELLOW}[5/6] 配置 i2c 权限...${NC}"
if groups | grep -q i2c; then
    echo -e "  ${GREEN}✅ 当前用户已在 i2c 组${NC}"
else
    if getent group i2c >/dev/null; then
        sudo usermod -aG i2c "$USER"
        echo -e "  ${GREEN}✅ 已将 $USER 加入 i2c 组${NC}"
        echo -e "  ${YELLOW}⚠ 需要注销并重新登录使权限生效${NC}"
    else
        echo -e "  ${YELLOW}⚠ i2c 组不存在，你可能需要 sudo 运行${NC}"
    fi
fi

# ── 6. 创建虚拟环境 ──
echo -e "${YELLOW}[6/6] 创建虚拟环境...${NC}"
if [ ! -d ".venv" ]; then
    $PYTHON -m venv .venv
    echo -e "  ${GREEN}✅ 虚拟环境已创建${NC}"
else
    echo -e "  ${GREEN}✅ 虚拟环境已存在${NC}"
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  ✅ 部署完成！${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "  运行方式:"
echo "    source .venv/bin/activate"
echo "    python3 main.py"
echo ""
echo "  或直接:"
echo "    .venv/bin/python3 main.py"
echo ""

# 询问是否立即运行
read -rp "是否立即运行? (y/N) " run
if [ "$run" = "y" ] || [ "$run" = "Y" ]; then
    .venv/bin/python3 main.py
fi
