<# 
    DDC/CI Monitor Control - Windows 一键部署脚本
    用法: 右键 → 使用 PowerShell 运行，或在终端执行:
          powershell -ExecutionPolicy Bypass -File scripts\deploy-windows.ps1
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  DDC/CI Monitor Control - Windows 部署" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── 1. 检查 Python ──
Write-Host "[1/5] 检查 Python..." -ForegroundColor Yellow
$python = $null
foreach ($cmd in @("python", "python3", "py")) {
    try {
        $ver = & $cmd --version 2>&1
        if ($ver -match "Python 3\.(\d+)") {
            $minor = [int]$Matches[1]
            if ($minor -ge 8) {
                $python = $cmd
                Write-Host "  ✅ 找到 $ver" -ForegroundColor Green
                break
            }
        }
    } catch {}
}
if (-not $python) {
    Write-Host "  ❌ 未找到 Python 3.8+，请先安装 Python" -ForegroundColor Red
    Write-Host "     下载: https://www.python.org/downloads/" -ForegroundColor Gray
    Read-Host "按 Enter 退出"
    exit 1
}

# ── 2. 检查 tkinter ──
Write-Host "[2/5] 检查 tkinter..." -ForegroundColor Yellow
$tkCheck = & $python -c "import tkinter; print('ok')" 2>&1
if ($tkCheck -ne "ok") {
    Write-Host "  ❌ tkinter 未安装" -ForegroundColor Red
    Write-Host "     请重新安装 Python 并勾选 'tcl/tk and IDLE'" -ForegroundColor Gray
    Read-Host "按 Enter 退出"
    exit 1
}
Write-Host "  ✅ tkinter 可用" -ForegroundColor Green

# ── 3. 创建虚拟环境 ──
Write-Host "[3/5] 创建虚拟环境..." -ForegroundColor Yellow
if (-not (Test-Path ".venv")) {
    & $python -m venv .venv
    Write-Host "  ✅ 虚拟环境已创建" -ForegroundColor Green
} else {
    Write-Host "  ✅ 虚拟环境已存在" -ForegroundColor Green
}

# ── 4. 安装 PyInstaller 并打包 ──
Write-Host "[4/5] 安装 PyInstaller 并打包 exe..." -ForegroundColor Yellow
& .\.venv\Scripts\pip.exe install --quiet pyinstaller 2>$null
& .\.venv\Scripts\pyinstaller.exe --noconfirm --onefile --windowed `
    --name "DDC-CI-Monitor-Control" --clean main.py 2>$null

if (Test-Path "dist\DDC-CI-Monitor-Control.exe") {
    $size = [math]::Round((Get-Item "dist\DDC-CI-Monitor-Control.exe").Length / 1MB, 1)
    Write-Host "  ✅ 打包成功: dist\DDC-CI-Monitor-Control.exe ($size MB)" -ForegroundColor Green
} else {
    Write-Host "  ❌ 打包失败，请检查错误信息" -ForegroundColor Red
    Read-Host "按 Enter 退出"
    exit 1
}

# ── 5. 清理临时文件 ──
Write-Host "[5/5] 清理临时文件..." -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "DDC-CI-Monitor-Control.spec") { Remove-Item -Force "DDC-CI-Monitor-Control.spec" }
Write-Host "  ✅ 清理完成" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  ✅ 部署完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "  exe 位置: $ProjectRoot\dist\DDC-CI-Monitor-Control.exe" -ForegroundColor White
Write-Host "  双击即可运行，无需安装 Python" -ForegroundColor Gray
Write-Host ""

# 询问是否立即运行
$run = Read-Host "是否立即运行? (y/N)"
if ($run -eq "y" -or $run -eq "Y") {
    Start-Process "dist\DDC-CI-Monitor-Control.exe"
}
