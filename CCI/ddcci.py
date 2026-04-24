"""
DDC/CI 后端模块 - 跨平台显示器控制
- Windows: 通过 dxva2.dll API
- Linux:   通过 ddcutil 命令行工具
使用 I2C 总线通过 HDMI/DP/DVI/VGA 与显示器通信
"""

import sys
import subprocess
import re
import logging
from dataclasses import dataclass, field
from typing import Optional, Any

_log = logging.getLogger("ddcci")

# ─── Windows API（仅 Windows 加载）──────────────────────────────────────────

if sys.platform == "win32":
    import ctypes
    import ctypes.wintypes as wintypes

    PHYSICAL_MONITOR_DESCRIPTION_SIZE = 128

    class PHYSICAL_MONITOR(ctypes.Structure):
        _fields_ = [
            ("hPhysicalMonitor", wintypes.HANDLE),
            ("szPhysicalMonitorDescription", wintypes.WCHAR * PHYSICAL_MONITOR_DESCRIPTION_SIZE),
        ]

    class MC_VCP_CODE_TYPE(ctypes.c_uint):
        MC_MOMENTARY = 0
        MC_SET_PARAMETER = 1

    _user32 = ctypes.windll.user32
    _dxva2 = ctypes.windll.dxva2

    _EnumDisplayMonitors = _user32.EnumDisplayMonitors
    _EnumDisplayMonitors.restype = wintypes.BOOL

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )

    _GetNumberOfPhysicalMonitorsFromHMONITOR = _dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR
    _GetNumberOfPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL
    _GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]

    _GetPhysicalMonitorsFromHMONITOR = _dxva2.GetPhysicalMonitorsFromHMONITOR
    _GetPhysicalMonitorsFromHMONITOR.restype = wintypes.BOOL
    _GetPhysicalMonitorsFromHMONITOR.argtypes = [
        wintypes.HMONITOR,
        wintypes.DWORD,
        ctypes.POINTER(PHYSICAL_MONITOR),
    ]

    _DestroyPhysicalMonitors = _dxva2.DestroyPhysicalMonitors
    _DestroyPhysicalMonitors.restype = wintypes.BOOL
    _DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR)]

    _GetVCPFeatureAndVCPFeatureReply = _dxva2.GetVCPFeatureAndVCPFeatureReply
    _GetVCPFeatureAndVCPFeatureReply.restype = wintypes.BOOL
    _GetVCPFeatureAndVCPFeatureReply.argtypes = [
        wintypes.HANDLE,
        wintypes.BYTE,
        ctypes.POINTER(MC_VCP_CODE_TYPE),
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
    ]

    _SetVCPFeature = _dxva2.SetVCPFeature
    _SetVCPFeature.restype = wintypes.BOOL
    _SetVCPFeature.argtypes = [wintypes.HANDLE, wintypes.BYTE, wintypes.DWORD]

    _GetCapabilitiesStringLength = _dxva2.GetCapabilitiesStringLength
    _GetCapabilitiesStringLength.restype = wintypes.BOOL
    _GetCapabilitiesStringLength.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]

    _CapabilitiesRequestAndCapabilitiesReply = _dxva2.CapabilitiesRequestAndCapabilitiesReply
    _CapabilitiesRequestAndCapabilitiesReply.restype = wintypes.BOOL
    _CapabilitiesRequestAndCapabilitiesReply.argtypes = [
        wintypes.HANDLE,
        ctypes.c_char_p,
        wintypes.DWORD,
    ]


# ─── VCP 码定义 ───────────────────────────────────────────────────────────────

# 常见 VCP 码及其名称 (来自 MCCS 标准)
VCP_CODES = {
    0x02: ("新控制值", "New Control Value"),
    0x04: ("恢复出厂设置", "Restore Factory Defaults"),
    0x05: ("恢复亮度/对比度默认值", "Restore Brightness/Contrast Defaults"),
    0x08: ("恢复颜色默认值", "Restore Color Defaults"),
    0x0B: ("色温增量", "Color Temperature Increment"),
    0x0C: ("色温请求", "Color Temperature Request"),
    0x10: ("亮度", "Brightness"),
    0x12: ("对比度", "Contrast"),
    0x14: ("颜色预设", "Select Color Preset"),
    0x16: ("视频增益: 红", "Video Gain: Red"),
    0x18: ("视频增益: 绿", "Video Gain: Green"),
    0x1A: ("视频增益: 蓝", "Video Gain: Blue"),
    0x1E: ("自动设置", "Auto Setup"),
    0x20: ("水平位置", "Horizontal Position"),
    0x30: ("垂直位置", "Vertical Position"),
    0x52: ("活动控制", "Active Control"),
    0x60: ("输入源", "Input Source"),
    0x62: ("音量", "Audio Speaker Volume"),
    0x6C: ("视频黑级: 红", "Video Black Level: Red"),
    0x6E: ("视频黑级: 绿", "Video Black Level: Green"),
    0x70: ("视频黑级: 蓝", "Video Black Level: Blue"),
    0x72: ("伽马", "Gamma"),
    0x86: ("显示缩放", "Display Scaling"),
    0x87: ("锐度", "Sharpness"),
    0x8D: ("静音/黑屏", "Audio Mute / Screen Blank"),
    0xAC: ("水平扫描频率", "Horizontal Frequency"),
    0xAE: ("垂直扫描频率 (刷新率)", "Vertical Frequency"),
    0xB2: ("子像素布局", "Flat Panel Sub-Pixel Layout"),
    0xB6: ("显示技术类型", "Display Technology Type"),
    0xC0: ("使用时间", "Display Usage Time"),
    0xC6: ("应用启用键", "Application Enable Key"),
    0xC8: ("显示控制器类型", "Display Controller Type"),
    0xC9: ("固件版本", "Display Firmware Level"),
    0xCA: ("OSD/按键控制", "OSD/Button Control"),
    0xCC: ("OSD 语言", "OSD Language"),
    0xD6: ("电源模式", "Power Mode"),
    0xDC: ("显示模式", "Display Mode"),
    0xDF: ("VCP 版本", "VCP Version"),
}

# 输入源映射
INPUT_SOURCE_NAMES = {
    0x01: "VGA-1",
    0x02: "VGA-2",
    0x03: "DVI-1",
    0x04: "DVI-2",
    0x05: "Composite Video 1",
    0x06: "Composite Video 2",
    0x07: "S-Video-1",
    0x08: "S-Video-2",
    0x09: "Tuner-1",
    0x0A: "Tuner-2",
    0x0B: "Tuner-3",
    0x0C: "Component Video 1",
    0x0D: "Component Video 2",
    0x0E: "Component Video 3",
    0x0F: "DisplayPort-1",
    0x10: "DisplayPort-2",
    0x11: "HDMI-1",
    0x12: "HDMI-2",
}

# 电源模式映射
POWER_MODE_NAMES = {
    0x01: "开启 (DPM: On, DPMS: Off)",
    0x02: "待机 (DPM: Off, DPMS: Standby)",
    0x03: "挂起 (DPM: Off, DPMS: Suspend)",
    0x04: "关闭 (DPM: Off, DPMS: Off)",
    0x05: "关闭显示器 (Write only)",
}

# 颜色预设映射
COLOR_PRESET_NAMES = {
    0x01: "sRGB",
    0x02: "Display Native",
    0x04: "5000 K",
    0x05: "6500 K",
    0x06: "7500 K",
    0x07: "8200 K",
    0x08: "9300 K",
    0x0A: "11500 K",
    0x0B: "用户自定义 1",
    0x0C: "用户自定义 2",
    0x0D: "用户自定义 3",
}

# 显示模式映射
DISPLAY_MODE_NAMES = {
    0x00: "标准/默认",
    0x01: "办公",
    0x02: "混合",
    0x03: "电影",
    0x04: "照片",
    0x05: "游戏",
}


# ─── 数据类 ───────────────────────────────────────────────────────────────────

@dataclass
class VCPValue:
    code: int
    current: int
    maximum: int
    name_cn: str = ""
    name_en: str = ""

    @property
    def hex_code(self) -> str:
        return f"0x{self.code:02X}"


@dataclass
class MonitorInfo:
    index: int
    handle: Any = None       # Windows: HANDLE; Linux: i2c bus number (int)
    hmonitor: Any = None     # Windows: HMONITOR; Linux: unused
    description: str = ""
    capabilities: str = ""
    vcp_values: dict = field(default_factory=dict)


# ─── DDC/CI 控制器（基类） ────────────────────────────────────────────────────

class DDCCIControllerBase:
    """DDC/CI 控制器接口"""

    def __init__(self):
        self.monitors: list[MonitorInfo] = []

    def detect_monitors(self) -> list[MonitorInfo]:
        raise NotImplementedError

    def get_capabilities(self, monitor_index: int) -> str:
        raise NotImplementedError

    def get_vcp(self, monitor_index: int, vcp_code: int) -> Optional[VCPValue]:
        raise NotImplementedError

    def set_vcp(self, monitor_index: int, vcp_code: int, value: int) -> bool:
        raise NotImplementedError

    def scan_vcp(self, monitor_index: int) -> dict[int, VCPValue]:
        """扫描显示器支持的所有常用 VCP 功能"""
        results = {}
        for code in VCP_CODES:
            val = self.get_vcp(monitor_index, code)
            if val is not None:
                results[code] = val
        if monitor_index < len(self.monitors):
            self.monitors[monitor_index].vcp_values = results
        return results

    def close(self):
        pass

    def __del__(self):
        self.close()


# ─── Windows 后端 ─────────────────────────────────────────────────────────────

if sys.platform == "win32":

    class _WindowsDDCCI(DDCCIControllerBase):
        """DDC/CI 控制器 - 通过 Windows dxva2.dll API"""

        def __init__(self):
            super().__init__()
            self._physical_monitors: list = []
            self._hmonitors: list = []

        def detect_monitors(self) -> list[MonitorInfo]:
            self.close()
            self.monitors.clear()
            self._physical_monitors.clear()
            self._hmonitors.clear()

            hmonitors = []

            def _callback(hmonitor, hdc, lprect, lparam):
                hmonitors.append(wintypes.HMONITOR(hmonitor))
                return True

            callback = MONITORENUMPROC(_callback)
            _EnumDisplayMonitors(None, None, callback, 0)

            _log.debug("Windows: 枚举逻辑显示器, 找到 %d 个 hmonitor", len(hmonitors))

            monitor_index = 0
            for hmon in hmonitors:
                count = wintypes.DWORD()
                if not _GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(count)):
                    _log.debug("  hmonitor %s: GetNumberOfPhysicalMonitors 失败", hmon)
                    continue
                if count.value == 0:
                    continue

                phys_array = (PHYSICAL_MONITOR * count.value)()
                if not _GetPhysicalMonitorsFromHMONITOR(hmon, count.value, phys_array):
                    _log.debug("  hmonitor %s: GetPhysicalMonitors 失败", hmon)
                    continue

                for i in range(count.value):
                    pm = phys_array[i]
                    desc = pm.szPhysicalMonitorDescription or f"显示器 {monitor_index}"
                    info = MonitorInfo(
                        index=monitor_index,
                        handle=pm.hPhysicalMonitor,
                        hmonitor=hmon,
                        description=desc,
                    )
                    self.monitors.append(info)
                    self._physical_monitors.append(pm)
                    self._hmonitors.append(hmon)
                    _log.debug("  发现显示器 %d: %s", monitor_index, desc)
                    monitor_index += 1

            _log.info("检测到 %d 个物理显示器 (Windows dxva2)", len(self.monitors))
            return self.monitors

        def get_capabilities(self, monitor_index: int) -> str:
            if monitor_index >= len(self.monitors):
                return ""
            handle = self.monitors[monitor_index].handle
            str_len = wintypes.DWORD()
            if not _GetCapabilitiesStringLength(handle, ctypes.byref(str_len)):
                return ""
            if str_len.value == 0:
                return ""
            buf = ctypes.create_string_buffer(str_len.value)
            if not _CapabilitiesRequestAndCapabilitiesReply(handle, buf, str_len.value):
                return ""
            caps = buf.value.decode("ascii", errors="replace")
            self.monitors[monitor_index].capabilities = caps
            return caps

        def get_vcp(self, monitor_index: int, vcp_code: int) -> Optional[VCPValue]:
            if monitor_index >= len(self.monitors):
                return None
            handle = self.monitors[monitor_index].handle
            vcp_type = MC_VCP_CODE_TYPE()
            current = wintypes.DWORD()
            maximum = wintypes.DWORD()
            if not _GetVCPFeatureAndVCPFeatureReply(
                handle,
                wintypes.BYTE(vcp_code),
                ctypes.byref(vcp_type),
                ctypes.byref(current),
                ctypes.byref(maximum),
            ):
                return None
            names = VCP_CODES.get(vcp_code, ("未知", "Unknown"))
            return VCPValue(
                code=vcp_code,
                current=current.value,
                maximum=maximum.value,
                name_cn=names[0],
                name_en=names[1],
            )

        def set_vcp(self, monitor_index: int, vcp_code: int, value: int) -> bool:
            if monitor_index >= len(self.monitors):
                return False
            handle = self.monitors[monitor_index].handle
            ok = bool(_SetVCPFeature(handle, wintypes.BYTE(vcp_code), wintypes.DWORD(value)))
            if ok:
                _log.debug("SetVCP 显示器%d 0x%02X=%d 成功", monitor_index, vcp_code, value)
            else:
                _log.warning("SetVCP 显示器%d 0x%02X=%d 失败", monitor_index, vcp_code, value)
            return ok

        def close(self):
            for pm in self._physical_monitors:
                arr = (PHYSICAL_MONITOR * 1)(pm)
                _DestroyPhysicalMonitors(1, arr)
            self._physical_monitors.clear()


# ─── Linux 后端 (ddcutil) ─────────────────────────────────────────────────────

if sys.platform == "linux":

    class _LinuxDDCCI(DDCCIControllerBase):
        """DDC/CI 控制器 - 通过 ddcutil 命令行工具"""

        @staticmethod
        def _run(args: list[str], timeout: float = 5.0) -> Optional[str]:
            try:
                _log.debug("ddcutil %s", " ".join(args))
                r = subprocess.run(
                    ["ddcutil"] + args,
                    capture_output=True, text=True, timeout=timeout,
                )
                if r.returncode == 0:
                    return r.stdout
                _log.debug("ddcutil 返回 %d: %s", r.returncode, r.stderr.strip())
            except FileNotFoundError:
                _log.error("ddcutil 未安装，请执行: sudo apt install ddcutil")
            except subprocess.TimeoutExpired:
                _log.warning("ddcutil 超时 (%.1fs)", timeout)
            return None

        def detect_monitors(self) -> list[MonitorInfo]:
            self.monitors.clear()
            out = self._run(["detect"], timeout=10.0)
            if not out:
                return self.monitors

            # 解析 ddcutil detect 输出
            # Display 1
            #    I2C bus:  /dev/i2c-4
            #    ...
            #    Monitor:  DEL - Dell U2722D
            current_idx = -1
            current_bus = -1
            current_desc = ""

            for line in out.splitlines():
                m = re.match(r"^Display\s+(\d+)", line)
                if m:
                    # 保存上一个
                    if current_idx >= 0 and current_bus >= 0:
                        self.monitors.append(MonitorInfo(
                            index=current_idx,
                            handle=current_bus,
                            description=current_desc or f"显示器 {current_idx}",
                        ))
                    current_idx = int(m.group(1)) - 1
                    current_bus = -1
                    current_desc = ""
                    continue

                m = re.match(r"\s+I2C bus:\s+/dev/i2c-(\d+)", line)
                if m:
                    current_bus = int(m.group(1))
                    continue

                m = re.match(r"\s+Monitor:\s+(.+)", line)
                if m:
                    current_desc = m.group(1).strip()

            # 最后一个
            if current_idx >= 0 and current_bus >= 0:
                self.monitors.append(MonitorInfo(
                    index=current_idx,
                    handle=current_bus,
                    description=current_desc or f"显示器 {current_idx}",
                ))

            _log.info("检测到 %d 个物理显示器 (Linux ddcutil)", len(self.monitors))
            return self.monitors

        def get_capabilities(self, monitor_index: int) -> str:
            if monitor_index >= len(self.monitors):
                return ""
            bus = self.monitors[monitor_index].handle
            out = self._run(["capabilities", "--bus", str(bus)], timeout=15.0)
            if not out:
                return ""
            self.monitors[monitor_index].capabilities = out
            return out

        def get_vcp(self, monitor_index: int, vcp_code: int) -> Optional[VCPValue]:
            if monitor_index >= len(self.monitors):
                return None
            bus = self.monitors[monitor_index].handle
            out = self._run(["getvcp", f"0x{vcp_code:02x}", "--bus", str(bus)])
            if not out:
                return None

            # 解析: VCP code 0x10 (Brightness                    ): current value =    70, max value =   100
            m = re.search(
                r"current\s+value\s*=\s*(\d+).*?max\s+value\s*=\s*(\d+)", out
            )
            if not m:
                return None

            names = VCP_CODES.get(vcp_code, ("未知", "Unknown"))
            return VCPValue(
                code=vcp_code,
                current=int(m.group(1)),
                maximum=int(m.group(2)),
                name_cn=names[0],
                name_en=names[1],
            )

        def set_vcp(self, monitor_index: int, vcp_code: int, value: int) -> bool:
            if monitor_index >= len(self.monitors):
                return False
            bus = self.monitors[monitor_index].handle
            out = self._run(["setvcp", f"0x{vcp_code:02x}", str(value), "--bus", str(bus)])
            ok = out is not None
            if ok:
                _log.debug("setvcp bus%d 0x%02X=%d 成功", bus, vcp_code, value)
            else:
                _log.warning("setvcp bus%d 0x%02X=%d 失败", bus, vcp_code, value)
            return ok


# ─── 工厂函数 ─────────────────────────────────────────────────────────────────

def DDCCIController() -> DDCCIControllerBase:
    """根据当前操作系统自动创建对应的 DDC/CI 控制器"""
    if sys.platform == "win32":
        return _WindowsDDCCI()
    elif sys.platform == "linux":
        return _LinuxDDCCI()
    else:
        raise RuntimeError(
            f"不支持的操作系统: {sys.platform}\n"
            "目前仅支持 Windows 和 Linux"
        )
