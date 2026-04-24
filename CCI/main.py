"""
DDC/CI 显示器控制上位机 - 跨平台 GUI (Windows / Linux)
基于 tkinter (Python 内置)
"""

import os
import sys
import logging
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

from ddcci import (
    DDCCIController, VCP_CODES, INPUT_SOURCE_NAMES,
    POWER_MODE_NAMES, COLOR_PRESET_NAMES, DISPLAY_MODE_NAMES,
)


# ─── 日志配置 ─────────────────────────────────────────────────────────────────

def _setup_logging():
    """配置日志：同时输出到文件和控制台"""
    log_dir = os.path.join(os.path.dirname(os.path.abspath(
        sys.argv[0] if not getattr(sys, 'frozen', False) else sys.executable
    )), "logs")
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(
        log_dir, f"ddcci_{datetime.now():%Y%m%d_%H%M%S}.log"
    )

    logger = logging.getLogger("ddcci")
    logger.setLevel(logging.DEBUG)

    # 文件 handler — 详细日志
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(fh)

    # 控制台 handler — 简略日志
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(ch)

    logger.info(f"日志文件: {log_file}")
    logger.info(f"系统: {sys.platform} / Python {sys.version.split()[0]}")
    return logger


_logger = _setup_logging()


# ─── 现代暗色主题 ────────────────────────────────────────────────────────────

C = {
    "bg":         "#181a1f",
    "bg2":        "#1e2127",
    "card":       "#252830",
    "card_hover": "#2c2f38",
    "fg":         "#e0e0e0",
    "fg2":        "#9da5b4",
    "accent":     "#4d8ee9",
    "accent_h":   "#5c9cf5",
    "accent_dim": "#2d4a7a",
    "input":      "#21242b",
    "border":     "#333842",
    "green":      "#61d98e",
    "cyan":       "#56d4c8",
    "red":        "#e06c75",
    "orange":     "#d19a66",
    "yellow":     "#e5c07b",
    "blue":       "#61afef",
    "purple":     "#c678dd",
    "trough":     "#333842",
    "status":     "#2d4a7a",
}

FONT = "Microsoft YaHei UI"
MONO = "Consolas"


# ─── 工具函数 ─────────────────────────────────────────────────────────────────

def make_btn(parent, text, command, bg=None, fg="white", width=None, bold=False, padx=6, pady=4):
    """创建统一风格的按钮"""
    bg = bg or C["accent"]
    font = (FONT, 9, "bold") if bold else (FONT, 9)
    btn = tk.Button(parent, text=text, command=command,
                    bg=bg, fg=fg, activebackground=C["accent_h"], activeforeground="white",
                    relief="flat", bd=0, padx=padx, pady=pady, font=font, cursor="hand2")
    if width:
        btn.config(width=width)
    # 悬停效果
    hover_bg = C["accent_h"] if bg == C["accent"] else bg
    btn.bind("<Enter>", lambda e, b=btn, h=hover_bg: b.config(bg=h))
    btn.bind("<Leave>", lambda e, b=btn, o=bg: b.config(bg=o))
    return btn


def make_card(parent, title=None):
    """创建卡片容器"""
    outer = tk.Frame(parent, bg=C["border"], bd=0)
    card = tk.Frame(outer, bg=C["card"], bd=0)
    card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

    if title:
        header = tk.Frame(card, bg=C["card"], bd=0)
        header.pack(fill=tk.X, padx=16, pady=(12, 0))
        tk.Label(header, text=title, bg=C["card"], fg=C["accent"],
                 font=(FONT, 10, "bold")).pack(anchor="w")
        sep = tk.Frame(card, bg=C["border"], height=1)
        sep.pack(fill=tk.X, padx=16, pady=(6, 0))

    content = tk.Frame(card, bg=C["card"], bd=0)
    content.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)
    return outer, content


# ─── 浮动提示气泡 ────────────────────────────────────────────────────────────

# 滑块提示语 — { vcp_code: { 区间: 文字 } }
SLIDER_TIPS = {
    0x10: [  # 亮度
        (0, 5,    "🌑 暗到伸手不见五指"),
        (5, 15,   "🌙 夜猫子护眼模式"),
        (15, 30,  "🌘 温柔的光~"),
        (30, 50,  "🌤 刚刚好的亮度"),
        (50, 70,  "☀️ 明亮舒适！"),
        (70, 85,  "🔆 阳光满满~"),
        (85, 95,  "💡 好亮！注意护眼"),
        (95, 101,  "🌟 太阳直射！闪瞎眼"),
    ],
    0x12: [  # 对比度
        (0, 20,   "🫧 朦胧梦幻感"),
        (20, 40,  "🎨 柔和色调"),
        (40, 60,  "✨ 恰到好处"),
        (60, 80,  "🖼 清晰锐利！"),
        (80, 101,  "💥 对比拉满！"),
    ],
    0x62: [  # 音量
        (0, 1,    "🔇 静音...安静的世界"),
        (1, 20,   "🔈 轻声细语~"),
        (20, 40,  "🔉 舒适的音量"),
        (40, 60,  "🎵 正在享受~"),
        (60, 80,  "🔊 嗨起来！"),
        (80, 101,  "📢 邻居要来敲门了！"),
    ],
    0x87: [  # 锐度
        (0, 2,    "🫧 柔化美颜"),
        (2, 4,    "🖼 自然清晰"),
        (4, 6,    "🔍 锐利如刀"),
        (6, 101,   "💎 像素级锐利！"),
    ],
    0x16: [  # 红色增益
        (0, 80,   "❄️ 冷色调偏蓝"),
        (80, 130, "🎨 自然红"),
        (130, 200,"🌹 暖暖的红~"),
        (200, 256,"🔥 红红火火！"),
    ],
    0x18: [  # 绿色增益
        (0, 80,   "🍂 少了些绿意"),
        (80, 130, "🌿 自然绿"),
        (130, 200,"🌲 绿意盎然~"),
        (200, 256,"💚 绿到发光！"),
    ],
    0x1A: [  # 蓝色增益
        (0, 80,   "🌅 暖色调"),
        (80, 130, "🌊 自然蓝"),
        (130, 200,"💎 冷色调偏蓝~"),
        (200, 256,"🧊 冰冰蓝！"),
    ],
}


class ToastBubble:
    """浮动提示气泡 — 带淡入 / 淡出动画，拖动期间不闪烁"""

    _FADE_STEP = 20       # 每帧间隔 ms
    _FADE_IN_STEPS = 6    # 淡入帧数
    _FADE_OUT_STEPS = 8   # 淡出帧数
    _MAX_ALPHA = 0.92
    _FLOAT_PX = 6         # 上浮像素
    _LINGER_MS = 800      # 松手后停留时间

    # 状态
    _ST_HIDDEN = 0
    _ST_FADING_IN = 1
    _ST_VISIBLE = 2
    _ST_FADING_OUT = 3

    def __init__(self, root):
        self.root = root
        self._toplevel = None
        self._hide_id = None
        self._anim_id = None
        self._alpha = 0.0
        self._target_x = 0
        self._target_y = 0
        self._state = self._ST_HIDDEN

    def show(self, text: str, x: int, y: int):
        """持续拖动时调用 — 更新文字 / 位置，不闪烁"""
        # 取消挂起的淡出定时器（用户还在拖）
        if self._hide_id is not None:
            self.root.after_cancel(self._hide_id)
            self._hide_id = None

        self._ensure_toplevel()

        self._label.config(text=text)
        self._toplevel.update_idletasks()
        w = self._toplevel.winfo_reqwidth()
        h = self._toplevel.winfo_reqheight()
        self._target_x = x - w // 2
        self._target_y = y - h - 8

        if self._state == self._ST_HIDDEN:
            # 首次出现 → 淡入
            self._alpha = 0.0
            self._toplevel.attributes("-alpha", 0)
            self._toplevel.geometry(
                f"+{self._target_x}+{self._target_y + self._FLOAT_PX}")
            self._toplevel.deiconify()
            self._state = self._ST_FADING_IN
            self._fade_in(0)

        elif self._state == self._ST_FADING_OUT:
            # 正在淡出 → 取消淡出，直接恢复可见
            if self._anim_id is not None:
                self.root.after_cancel(self._anim_id)
                self._anim_id = None
            self._alpha = self._MAX_ALPHA
            try:
                self._toplevel.attributes("-alpha", self._alpha)
                self._toplevel.geometry(
                    f"+{self._target_x}+{self._target_y}")
            except tk.TclError:
                pass
            self._state = self._ST_VISIBLE

        else:
            # 已可见 / 正在淡入 → 只更新位置
            try:
                self._toplevel.geometry(
                    f"+{self._target_x}+{self._target_y}")
            except tk.TclError:
                pass

    def schedule_hide(self):
        """松手时调用 — 延迟后淡出"""
        if self._hide_id is not None:
            self.root.after_cancel(self._hide_id)
        self._hide_id = self.root.after(self._LINGER_MS, self._start_fade_out)

    # ── 内部方法 ──

    def _ensure_toplevel(self):
        if self._toplevel is not None:
            return
        self._toplevel = tk.Toplevel(self.root)
        self._toplevel.overrideredirect(True)
        self._toplevel.attributes("-topmost", True)
        self._toplevel.configure(bg=C["card"])

        self._frame = tk.Frame(self._toplevel, bg=C["accent_dim"],
                                bd=0, padx=1, pady=1)
        self._frame.pack(fill=tk.BOTH, expand=True)

        self._inner = tk.Frame(self._frame, bg=C["card"])
        self._inner.pack(fill=tk.BOTH, expand=True)

        self._label = tk.Label(self._inner, text="", bg=C["card"],
                                fg=C["fg"], font=(FONT, 10),
                                padx=12, pady=6)
        self._label.pack()

    def _fade_in(self, step):
        if step >= self._FADE_IN_STEPS:
            self._state = self._ST_VISIBLE
            self._anim_id = None
            return
        t = (step + 1) / self._FADE_IN_STEPS
        self._alpha = self._MAX_ALPHA * t
        offset = int(self._FLOAT_PX * (1 - t))
        try:
            self._toplevel.attributes("-alpha", self._alpha)
            self._toplevel.geometry(
                f"+{self._target_x}+{self._target_y + offset}")
        except tk.TclError:
            return
        self._anim_id = self.root.after(
            self._FADE_STEP, self._fade_in, step + 1)

    def _start_fade_out(self):
        self._hide_id = None
        if self._state in (self._ST_VISIBLE, self._ST_FADING_IN):
            if self._anim_id is not None:
                self.root.after_cancel(self._anim_id)
                self._anim_id = None
            self._state = self._ST_FADING_OUT
            self._fade_out(0)

    def _fade_out(self, step):
        if step >= self._FADE_OUT_STEPS:
            if self._toplevel:
                self._toplevel.withdraw()
            self._state = self._ST_HIDDEN
            self._anim_id = None
            return
        t = (step + 1) / self._FADE_OUT_STEPS
        alpha = self._MAX_ALPHA * (1 - t)
        offset = int(self._FLOAT_PX * t)
        try:
            self._toplevel.attributes("-alpha", max(alpha, 0))
            self._toplevel.geometry(
                f"+{self._target_x}+{self._target_y - offset}")
        except tk.TclError:
            return
        self._anim_id = self.root.after(
            self._FADE_STEP, self._fade_out, step + 1)


def get_tip(vcp_code: int, value: int) -> str:
    """根据 VCP 码和值返回提示文字"""
    tips = SLIDER_TIPS.get(vcp_code)
    if not tips:
        return ""
    for lo, hi, text in tips:
        if lo <= value < hi:
            return text
    return ""


# ─── 滑块控件（实时生效） ────────────────────────────────────────────────────

class SliderControl(tk.Frame):
    """现代滑块控件 — 拖动过程中实时生效（带防抖）"""

    DEBOUNCE_MS = 80  # 防抖间隔 (DDC/CI I2C 总线约需 40-100ms/命令)

    def __init__(self, parent, label: str, vcp_code: int, color=None):
        super().__init__(parent, bg=C["card"])
        self.vcp_code = vcp_code
        self._updating = False
        self._callback = None
        self._last_sent = -1
        self._debounce_id = None
        self._toast = None  # 由外部设置

        label_fg = color or C["fg"]
        slider_color = color or C["accent"]

        # 标签
        self.label = tk.Label(self, text=label, width=8, anchor="w",
                              bg=C["card"], fg=label_fg,
                              font=(FONT, 9, "bold"))
        self.label.pack(side=tk.LEFT, padx=(0, 8))

        # 数值显示
        self.value_var = tk.IntVar(value=0)
        self.value_label = tk.Label(self, text="--", width=4, anchor="e",
                                    bg=C["input"], fg=C["green"],
                                    font=(MONO, 12, "bold"),
                                    padx=6, pady=2)
        self.value_label.pack(side=tk.RIGHT, padx=(8, 0))

        # 百分比标签
        self.pct_label = tk.Label(self, text="", width=4, anchor="w",
                                  bg=C["card"], fg=C["fg2"],
                                  font=(MONO, 9))
        self.pct_label.pack(side=tk.RIGHT)

        # 滑块 — 颜色与背景区分
        self.slider = tk.Scale(self, from_=0, to=100, orient=tk.HORIZONTAL,
                               variable=self.value_var, showvalue=False,
                               bg=slider_color, fg=C["fg"],
                               troughcolor=C["trough"],
                               highlightthickness=0, bd=0, width=16,
                               sliderrelief="flat",
                               activebackground="#ffffff",
                               command=self._on_changed)
        self.slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)

        # 松手后延迟隐藏气泡
        self.slider.bind("<ButtonRelease-1>", self._on_release)

    def set_toast(self, toast: "ToastBubble"):
        self._toast = toast

    def _on_release(self, _event):
        if self._toast:
            self._toast.schedule_hide()

    def _on_changed(self, value):
        v = int(float(value))
        if not self._updating:
            self.value_label.config(text=str(v))
            mx = self.slider.cget("to")
            if mx > 0:
                self.pct_label.config(text=f"{v*100//mx}%")
            # 显示提示气泡
            if self._toast:
                tip = get_tip(self.vcp_code, v)
                if tip:
                    sx = self.slider.winfo_rootx() + self.slider.winfo_width() // 2
                    sy = self.slider.winfo_rooty()
                    self._toast.show(f"{tip}  ({v})", sx, sy)
            # 防抖：取消上次计划，重新计划发送
            if self._debounce_id is not None:
                self.after_cancel(self._debounce_id)
            self._debounce_id = self.after(self.DEBOUNCE_MS, self._apply_now)

    def _apply_now(self):
        """防抖后实际发送命令"""
        self._debounce_id = None
        if self._callback and not self._updating:
            v = self.value_var.get()
            if v != self._last_sent:
                self._last_sent = v
                self._callback(self)

    def on_apply(self, callback):
        self._callback = callback

    def set_value(self, current: int, maximum: int):
        self._updating = True
        self.slider.config(to=maximum)
        self.value_var.set(current)
        self.value_label.config(text=str(current))
        self._last_sent = current
        if maximum > 0:
            self.pct_label.config(text=f"{current*100//maximum}%")
        self._updating = False

    def get_value(self) -> int:
        return self.value_var.get()


class MonitorControlWindow:
    """DDC/CI 显示器控制主窗口"""

    def __init__(self):
        self.controller = DDCCIController()
        self.current_monitor = -1

        self.root = tk.Tk()
        self.root.title("DDC/CI Monitor Control")
        self.root.geometry("920x760")
        self.root.minsize(800, 650)
        self.root.configure(bg=C["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # DPI 感知
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

        self._setup_style()
        self._setup_ui()

        # 创建浮动提示气泡并绑定到所有滑块
        self._toast = ToastBubble(self.root)
        for s in [self.brightness_slider, self.contrast_slider,
                  self.volume_slider, self.sharpness_slider,
                  self.red_gain_slider, self.green_gain_slider,
                  self.blue_gain_slider]:
            s.set_toast(self._toast)

        self.root.after(300, self._detect_monitors)

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TNotebook", background=C["bg"], borderwidth=0,
                         tabmargins=[0, 0, 0, 0])
        style.configure("TNotebook.Tab",
                         background=C["card"], foreground=C["fg2"],
                         padding=[16, 8], font=(FONT, 9, "bold"),
                         borderwidth=0)
        style.map("TNotebook.Tab",
                   background=[("selected", C["bg2"])],
                   foreground=[("selected", C["accent"])])
        style.layout("TNotebook.Tab", [
            ("Notebook.tab", {"sticky": "nswe", "children": [
                ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                    ("Notebook.label", {"side": "top", "sticky": ""})
                ]})
            ]})
        ])
        style.configure("TNotebook", tabposition="n")

        style.configure("TCombobox",
                         fieldbackground=C["input"], background=C["card"],
                         foreground=C["fg"], selectbackground=C["accent_dim"],
                         selectforeground=C["fg"],
                         font=(FONT, 9), borderwidth=0, padding=4)
        style.map("TCombobox",
                   fieldbackground=[("readonly", C["input"])],
                   selectbackground=[("readonly", C["accent_dim"])])

    def _setup_ui(self):
        # ── 顶部标题栏 ──
        header = tk.Frame(self.root, bg=C["bg2"], height=56)
        header.pack(fill=tk.X)
        header.pack_propagate(False)

        title_frame = tk.Frame(header, bg=C["bg2"])
        title_frame.pack(side=tk.LEFT, padx=20, fill=tk.Y)

        tk.Label(title_frame, text="DDC/CI", bg=C["bg2"], fg=C["accent"],
                 font=(FONT, 14, "bold")).pack(side=tk.LEFT, pady=14)
        tk.Label(title_frame, text="Monitor Control", bg=C["bg2"], fg=C["fg2"],
                 font=(FONT, 14)).pack(side=tk.LEFT, padx=(4, 0), pady=14)

        # 右侧操作区
        ctrl = tk.Frame(header, bg=C["bg2"])
        ctrl.pack(side=tk.RIGHT, padx=16, fill=tk.Y)

        self.refresh_btn = make_btn(ctrl, "  🔄 刷新  ", self._refresh_current)
        self.refresh_btn.pack(side=tk.RIGHT, pady=14)
        self.refresh_btn.config(state=tk.DISABLED)

        detect_btn = make_btn(ctrl, "  🔍 检测  ", self._detect_monitors,
                              bg=C["accent_dim"])
        detect_btn.pack(side=tk.RIGHT, padx=(0, 8), pady=14)

        # 显示器选择提示
        self._combo_hint = tk.Label(ctrl, text="👈 请先检测显示器",
                                     bg=C["bg2"], fg=C["yellow"],
                                     font=(FONT, 9, "bold"))
        self._combo_hint.pack(side=tk.RIGHT, padx=(0, 6), pady=16)

        self.monitor_var = tk.StringVar()
        self.monitor_combo = ttk.Combobox(ctrl, textvariable=self.monitor_var,
                                           state="readonly", width=32)
        self.monitor_combo.pack(side=tk.RIGHT, padx=(0, 8), pady=16)
        self.monitor_combo.bind("<<ComboboxSelected>>", self._on_monitor_changed)
        self._monitor_data = []

        # ── 主体区域 ──
        body = tk.Frame(self.root, bg=C["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=16, pady=(12, 0))

        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._setup_common_tab()
        self._setup_input_power_tab()
        self._setup_color_tab()
        self._setup_advanced_tab()
        self._setup_log_tab()

        # ── 状态栏 ──
        self.status_var = tk.StringVar(value="  Ready")
        status_bar = tk.Frame(self.root, bg=C["status"], height=28)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        status_bar.pack_propagate(False)
        tk.Label(status_bar, textvariable=self.status_var,
                 bg=C["status"], fg="#ccc", anchor="w",
                 font=(FONT, 8)).pack(side=tk.LEFT, fill=tk.Y, padx=8, pady=2)

        # 动态变色联系方式
        self._contact_label = tk.Label(
            status_bar,
            text="✨ 建议 & 维护请联系 VX: Q3175573050 ✨",
            bg=C["status"], fg="#61afef", anchor="e",
            font=(FONT, 10, "bold"),
        )
        self._contact_label.pack(side=tk.RIGHT, padx=10, pady=2)
        self._contact_colors = [
            "#61afef", "#c678dd", "#e06c75", "#e5c07b",
            "#98c379", "#56b6c2", "#d19a66",
        ]
        self._contact_ci = 0
        self._animate_contact()

    # ── Tab 1: 常用控制 ──────────────────────────────────────────────────────

    def _setup_common_tab(self):
        tab = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(tab, text="  常用控制  ")

        # 滑块卡片
        card_out, card = make_card(tab, "参数调节  —  拖动滑块松手即生效")
        card_out.pack(fill=tk.X, pady=(0, 10))

        self.brightness_slider = SliderControl(card, "亮度", 0x10, C["yellow"])
        self.brightness_slider.on_apply(self._set_vcp_from_slider)
        self.brightness_slider.pack(fill=tk.X, pady=3)

        self.contrast_slider = SliderControl(card, "对比度", 0x12, C["orange"])
        self.contrast_slider.on_apply(self._set_vcp_from_slider)
        self.contrast_slider.pack(fill=tk.X, pady=3)

        self.volume_slider = SliderControl(card, "音量", 0x62, C["blue"])
        self.volume_slider.on_apply(self._set_vcp_from_slider)
        self.volume_slider.pack(fill=tk.X, pady=3)

        self.sharpness_slider = SliderControl(card, "锐度", 0x87, C["purple"])
        self.sharpness_slider.on_apply(self._set_vcp_from_slider)
        self.sharpness_slider.pack(fill=tk.X, pady=3)

        # 快捷预设
        card_out2, card2 = make_card(tab, "快捷预设")
        card_out2.pack(fill=tk.X)

        btn_row = tk.Frame(card2, bg=C["card"])
        btn_row.pack(fill=tk.X)

        presets = [
            ("  0%  ", 0), (" 25%  ", 25), (" 50%  ", 50),
            (" 75%  ", 75), (" 100% ", 100),
        ]
        for text, val in presets:
            make_btn(btn_row, text,
                     lambda v=val: self._quick_set(0x10, v),
                     bg=C["accent_dim"], pady=6).pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X)

    # ── Tab 2: 输入/电源 ─────────────────────────────────────────────────────

    def _setup_input_power_tab(self):
        tab = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(tab, text="  输入 / 电源  ")

        # 输入源
        co, c = make_card(tab, "输入源切换")
        co.pack(fill=tk.X, pady=(0, 10))

        row = tk.Frame(c, bg=C["card"])
        row.pack(fill=tk.X)

        self.input_var = tk.StringVar()
        self.input_combo = ttk.Combobox(row, textvariable=self.input_var,
                                         state="readonly", width=28)
        self._input_data = list(INPUT_SOURCE_NAMES.items())
        self.input_combo["values"] = [f"0x{cd:02X}  {n}" for cd, n in self._input_data]
        self.input_combo.pack(side=tk.LEFT, padx=(0, 8))

        make_btn(row, " 切换 ", self._apply_input_source).pack(side=tk.LEFT, padx=4)

        self.input_current_var = tk.StringVar(value="--")
        tk.Label(row, textvariable=self.input_current_var, bg=C["card"],
                 fg=C["cyan"], font=(FONT, 10, "bold")).pack(side=tk.LEFT, padx=12)

        # 电源模式
        co2, c2 = make_card(tab, "电源控制")
        co2.pack(fill=tk.X, pady=(0, 10))

        row2 = tk.Frame(c2, bg=C["card"])
        row2.pack(fill=tk.X)

        self.power_var = tk.StringVar()
        self.power_combo = ttk.Combobox(row2, textvariable=self.power_var,
                                         state="readonly", width=36)
        self._power_data = list(POWER_MODE_NAMES.items())
        self.power_combo["values"] = [f"0x{cd:02X}  {n}" for cd, n in self._power_data]
        self.power_combo.pack(side=tk.LEFT, padx=(0, 8))

        make_btn(row2, " 应用 ", self._apply_power_mode).pack(side=tk.LEFT, padx=4)

        self.power_current_var = tk.StringVar(value="--")
        tk.Label(row2, textvariable=self.power_current_var, bg=C["card"],
                 fg=C["cyan"], font=(FONT, 10, "bold")).pack(side=tk.LEFT, padx=12)

        # 显示模式
        co3, c3 = make_card(tab, "显示模式")
        co3.pack(fill=tk.X, pady=(0, 10))

        row3 = tk.Frame(c3, bg=C["card"])
        row3.pack(fill=tk.X)

        self.mode_var = tk.StringVar()
        self.mode_combo = ttk.Combobox(row3, textvariable=self.mode_var,
                                        state="readonly", width=28)
        self._mode_data = list(DISPLAY_MODE_NAMES.items())
        self.mode_combo["values"] = [f"0x{cd:02X}  {n}" for cd, n in self._mode_data]
        self.mode_combo.pack(side=tk.LEFT, padx=(0, 8))

        make_btn(row3, " 应用 ", self._apply_display_mode).pack(side=tk.LEFT, padx=4)

        # OSD + 恢复
        co4, c4 = make_card(tab, "其他操作")
        co4.pack(fill=tk.X)

        row4 = tk.Frame(c4, bg=C["card"])
        row4.pack(fill=tk.X)

        make_btn(row4, " 启用 OSD ", lambda: self._set_vcp_direct(0xCA, 0x02),
                 bg=C["accent_dim"]).pack(side=tk.LEFT, padx=3)
        make_btn(row4, " 禁用 OSD ", lambda: self._set_vcp_direct(0xCA, 0x01),
                 bg=C["accent_dim"]).pack(side=tk.LEFT, padx=3)

        spacer = tk.Frame(row4, bg=C["card"], width=24)
        spacer.pack(side=tk.LEFT)

        make_btn(row4, " 恢复出厂 ", lambda: self._factory_reset(0x04),
                 bg=C["red"], bold=True).pack(side=tk.LEFT, padx=3)
        make_btn(row4, " 恢复亮度/对比度 ", lambda: self._factory_reset(0x05),
                 bg=C["accent_dim"]).pack(side=tk.LEFT, padx=3)
        make_btn(row4, " 恢复颜色 ", lambda: self._factory_reset(0x08),
                 bg=C["accent_dim"]).pack(side=tk.LEFT, padx=3)

    # ── Tab 3: 颜色设置 ──────────────────────────────────────────────────────

    def _setup_color_tab(self):
        tab = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(tab, text="  颜色设置  ")

        # 颜色预设
        co, c = make_card(tab, "颜色预设")
        co.pack(fill=tk.X, pady=(0, 10))

        row = tk.Frame(c, bg=C["card"])
        row.pack(fill=tk.X)

        self.color_preset_var = tk.StringVar()
        self.color_preset_combo = ttk.Combobox(row, textvariable=self.color_preset_var,
                                                state="readonly", width=24)
        self._color_preset_data = list(COLOR_PRESET_NAMES.items())
        self.color_preset_combo["values"] = [f"0x{cd:02X}  {n}" for cd, n in self._color_preset_data]
        self.color_preset_combo.pack(side=tk.LEFT, padx=(0, 8))

        make_btn(row, " 应用 ", self._apply_color_preset).pack(side=tk.LEFT, padx=4)

        self.color_preset_current_var = tk.StringVar(value="--")
        tk.Label(row, textvariable=self.color_preset_current_var, bg=C["card"],
                 fg=C["cyan"], font=(FONT, 10, "bold")).pack(side=tk.LEFT, padx=12)

        # RGB 增益
        co2, c2 = make_card(tab, "RGB 视频增益  —  拖动松手即生效")
        co2.pack(fill=tk.X, pady=(0, 10))

        self.red_gain_slider = SliderControl(c2, "Red", 0x16, C["red"])
        self.red_gain_slider.on_apply(self._set_vcp_from_slider)
        self.red_gain_slider.pack(fill=tk.X, pady=3)

        self.green_gain_slider = SliderControl(c2, "Green", 0x18, C["green"])
        self.green_gain_slider.on_apply(self._set_vcp_from_slider)
        self.green_gain_slider.pack(fill=tk.X, pady=3)

        self.blue_gain_slider = SliderControl(c2, "Blue", 0x1A, C["blue"])
        self.blue_gain_slider.on_apply(self._set_vcp_from_slider)
        self.blue_gain_slider.pack(fill=tk.X, pady=3)

        # 伽马
        co3, c3 = make_card(tab, "伽马")
        co3.pack(fill=tk.X)

        gamma_row = tk.Frame(c3, bg=C["card"])
        gamma_row.pack(fill=tk.X)

        for text, val in [("1.80", 0x50), ("2.00", 0x64), ("2.20", 0x78),
                          ("2.40", 0x8C), ("2.60", 0xA0)]:
            label = f"  {text}  " if text != "2.20" else " 2.20* "
            make_btn(gamma_row, label,
                     lambda v=val: self._set_vcp_direct(0x72, v),
                     bg=C["accent_dim"]).pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X)

    # ── Tab 4: 高级 ──────────────────────────────────────────────────────────

    def _setup_advanced_tab(self):
        tab = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(tab, text="  高级  ")

        # 原始 VCP 读写
        co, c = make_card(tab, "原始 VCP 读写")
        co.pack(fill=tk.X, pady=(0, 10))

        row1 = tk.Frame(c, bg=C["card"])
        row1.pack(fill=tk.X, pady=(0, 6))

        tk.Label(row1, text="VCP 码 (HEX)", bg=C["card"], fg=C["fg2"],
                 font=(FONT, 9)).pack(side=tk.LEFT)

        self.raw_vcp_var = tk.StringVar(value="10")
        tk.Entry(row1, textvariable=self.raw_vcp_var, width=6,
                 bg=C["input"], fg=C["green"], insertbackground=C["fg"],
                 font=(MONO, 12), relief="flat", bd=0).pack(side=tk.LEFT, padx=8)

        make_btn(row1, "  Read  ", self._raw_read).pack(side=tk.LEFT, padx=4)

        tk.Label(row1, text="  Value (DEC)", bg=C["card"], fg=C["fg2"],
                 font=(FONT, 9)).pack(side=tk.LEFT, padx=(12, 0))

        self.raw_value_var = tk.StringVar(value="0")
        tk.Entry(row1, textvariable=self.raw_value_var, width=6,
                 bg=C["input"], fg=C["orange"], insertbackground=C["fg"],
                 font=(MONO, 12), relief="flat", bd=0).pack(side=tk.LEFT, padx=8)

        make_btn(row1, " Write ", self._raw_write).pack(side=tk.LEFT, padx=4)

        self.raw_result_var = tk.StringVar(value="")
        tk.Label(c, textvariable=self.raw_result_var, bg=C["card"],
                 fg=C["cyan"], font=(MONO, 10), anchor="w",
                 wraplength=800, justify=tk.LEFT).pack(fill=tk.X, pady=(4, 0))

        # VCP 扫描
        co2, c2 = make_card(tab, "VCP 扫描")
        co2.pack(fill=tk.BOTH, expand=True)

        btn_row = tk.Frame(c2, bg=C["card"])
        btn_row.pack(fill=tk.X, pady=(0, 8))

        make_btn(btn_row, "  Scan All VCP  ", self._scan_all_vcp,
                 bg=C["accent_dim"]).pack(side=tk.LEFT, padx=(0, 8))
        make_btn(btn_row, "  Get Capabilities  ", self._get_capabilities,
                 bg=C["accent_dim"]).pack(side=tk.LEFT)

        text_frame = tk.Frame(c2, bg=C["border"])
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.scan_text = tk.Text(text_frame, height=10,
                                  bg=C["bg"], fg=C["fg"],
                                  insertbackground=C["fg"],
                                  font=(MONO, 9), relief="flat", bd=4,
                                  selectbackground=C["accent_dim"],
                                  wrap=tk.WORD, state=tk.DISABLED)
        scan_scroll = tk.Scrollbar(text_frame, command=self.scan_text.yview,
                                    bg=C["bg"], troughcolor=C["bg2"],
                                    highlightthickness=0, bd=0)
        self.scan_text.config(yscrollcommand=scan_scroll.set)
        scan_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.scan_text.pack(fill=tk.BOTH, expand=True)

    # ── Tab 5: 日志 ──────────────────────────────────────────────────────────

    def _setup_log_tab(self):
        tab = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(tab, text="  日志  ")

        co, c = make_card(tab)
        co.pack(fill=tk.BOTH, expand=True)

        btn_row = tk.Frame(c, bg=C["card"])
        btn_row.pack(fill=tk.X, pady=(0, 8))

        make_btn(btn_row, " 打开日志文件夹 ", self._open_log_folder,
                 bg=C["accent_dim"]).pack(side=tk.RIGHT, padx=(4, 0))
        make_btn(btn_row, " Clear ", self._clear_log,
                 bg=C["accent_dim"]).pack(side=tk.RIGHT)

        text_frame = tk.Frame(c, bg=C["border"])
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(text_frame, height=20,
                                 bg=C["bg"], fg=C["fg"],
                                 insertbackground=C["fg"],
                                 font=(MONO, 9), relief="flat", bd=4,
                                 selectbackground=C["accent_dim"],
                                 wrap=tk.WORD, state=tk.DISABLED)
        log_scroll = tk.Scrollbar(text_frame, command=self.log_text.yview,
                                   bg=C["bg"], troughcolor=C["bg2"],
                                   highlightthickness=0, bd=0)
        self.log_text.config(yscrollcommand=log_scroll.set)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(fill=tk.BOTH, expand=True)

    # ── 日志工具 ──────────────────────────────────────────────────────────────

    def _log(self, msg: str, level: str = "info"):
        self.log_text.config(state=tk.NORMAL)
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{ts}] {msg}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
        getattr(_logger, level, _logger.info)(msg)

    def _clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _open_log_folder(self):
        log_dir = os.path.join(os.path.dirname(os.path.abspath(
            sys.argv[0] if not getattr(sys, 'frozen', False) else sys.executable
        )), "logs")
        os.makedirs(log_dir, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(log_dir)
        elif sys.platform == "linux":
            import subprocess
            subprocess.Popen(["xdg-open", log_dir])

    def _set_scan_text(self, text: str):
        self.scan_text.config(state=tk.NORMAL)
        self.scan_text.delete("1.0", tk.END)
        self.scan_text.insert("1.0", text)
        self.scan_text.config(state=tk.DISABLED)

    # ── 显示器检测 ────────────────────────────────────────────────────────────

    def _detect_monitors(self):
        self._log("正在检测显示器...")
        self.monitor_combo.set("")
        self._monitor_data.clear()

        monitors = self.controller.detect_monitors()
        if not monitors:
            self._log("未检测到支持 DDC/CI 的显示器")
            self.status_var.set("  No DDC/CI monitors found")
            messagebox.showwarning(
                "未检测到显示器",
                "未检测到支持 DDC/CI 的物理显示器。\n\n"
                "请确认：\n"
                "1. 显示器已通过 HDMI/DP/DVI/VGA 连接\n"
                "2. 显示器的 DDC/CI 功能已开启\n"
                "3. 不是远程桌面/虚拟显示器",
            )
            return

        items = []
        for m in monitors:
            label = f"[{m.index}] {m.description}"
            items.append(label)
            self._monitor_data.append(m.index)

        self.monitor_combo["values"] = items
        self.monitor_combo.current(0)
        self._combo_hint.config(text="👆 点此切换显示器", fg=C["green"])
        self._on_monitor_changed(None)

        self._log(f"检测到 {len(monitors)} 个显示器")
        self.status_var.set(f"  {len(monitors)} monitor(s) detected")
        self.refresh_btn.config(state=tk.NORMAL)

    def _on_monitor_changed(self, event):
        idx = self.monitor_combo.current()
        if 0 <= idx < len(self._monitor_data):
            self.current_monitor = self._monitor_data[idx]
            desc = self.monitor_combo.get()
            self._combo_hint.config(
                text=f"✅ 已选择: {desc}", fg=C["green"]
            )
            self._refresh_current()

    # ── 刷新当前显示器数据 ────────────────────────────────────────────────────

    def _refresh_current(self):
        if self.current_monitor < 0:
            return

        self._log(f"正在刷新显示器 {self.current_monitor} 的数据...")
        self.status_var.set("  Reading monitor parameters...")

        val = self.controller.get_vcp(self.current_monitor, 0x10)
        if val:
            self.brightness_slider.set_value(val.current, val.maximum)
            self._log(f"  亮度: {val.current}/{val.maximum}")

        val = self.controller.get_vcp(self.current_monitor, 0x12)
        if val:
            self.contrast_slider.set_value(val.current, val.maximum)
            self._log(f"  对比度: {val.current}/{val.maximum}")

        val = self.controller.get_vcp(self.current_monitor, 0x62)
        if val:
            self.volume_slider.set_value(val.current, val.maximum)
            self._log(f"  音量: {val.current}/{val.maximum}")

        val = self.controller.get_vcp(self.current_monitor, 0x87)
        if val:
            self.sharpness_slider.set_value(val.current, val.maximum)
            self._log(f"  锐度: {val.current}/{val.maximum}")

        val = self.controller.get_vcp(self.current_monitor, 0x60)
        if val:
            name = INPUT_SOURCE_NAMES.get(val.current, f"0x{val.current:02X}")
            self.input_current_var.set(name)
            self._log(f"  输入源: {name}")

        val = self.controller.get_vcp(self.current_monitor, 0xD6)
        if val:
            name = POWER_MODE_NAMES.get(val.current, f"0x{val.current:02X}")
            self.power_current_var.set(name)
            self._log(f"  电源模式: {name}")

        val = self.controller.get_vcp(self.current_monitor, 0x14)
        if val:
            name = COLOR_PRESET_NAMES.get(val.current, f"0x{val.current:02X}")
            self.color_preset_current_var.set(name)
            self._log(f"  颜色预设: {name}")

        for slider, code, name in [
            (self.red_gain_slider, 0x16, "Red"),
            (self.green_gain_slider, 0x18, "Green"),
            (self.blue_gain_slider, 0x1A, "Blue"),
        ]:
            val = self.controller.get_vcp(self.current_monitor, code)
            if val:
                slider.set_value(val.current, val.maximum)
                self._log(f"  {name} Gain: {val.current}/{val.maximum}")

        self.status_var.set("  Data refreshed")
        self._log("数据刷新完成")

    # ── 设置 VCP ──────────────────────────────────────────────────────────────

    def _set_vcp_from_slider(self, slider: SliderControl):
        if self.current_monitor < 0:
            return
        value = slider.get_value()
        code = slider.vcp_code
        names = VCP_CODES.get(code, ("", ""))
        if self.controller.set_vcp(self.current_monitor, code, value):
            self._log(f"设置 {names[0]} (0x{code:02X}) = {value}")
            self.status_var.set(f"  {names[0]} → {value}")
        else:
            self._log(f"设置 {names[0]} (0x{code:02X}) 失败", "error")
            self.status_var.set(f"  Failed: {names[0]}")

    def _set_vcp_direct(self, code: int, value: int):
        if self.current_monitor < 0:
            return
        names = VCP_CODES.get(code, ("", ""))
        if self.controller.set_vcp(self.current_monitor, code, value):
            self._log(f"设置 {names[0]} (0x{code:02X}) = {value} (0x{value:02X})")
            self.status_var.set(f"  {names[0]} → {value}")
        else:
            self._log(f"设置 {names[0]} (0x{code:02X}) 失败", "error")

    def _quick_set(self, code: int, value: int):
        self._set_vcp_direct(code, value)
        if code == 0x10:
            val = self.controller.get_vcp(self.current_monitor, 0x10)
            if val:
                self.brightness_slider.set_value(val.current, val.maximum)

    def _apply_input_source(self):
        if self.current_monitor < 0:
            return
        idx = self.input_combo.current()
        if idx >= 0:
            code = self._input_data[idx][0]
            self._set_vcp_direct(0x60, code)
            self.root.after(1000, self._refresh_input_source)

    def _refresh_input_source(self):
        val = self.controller.get_vcp(self.current_monitor, 0x60)
        if val:
            name = INPUT_SOURCE_NAMES.get(val.current, f"0x{val.current:02X}")
            self.input_current_var.set(name)

    def _apply_power_mode(self):
        if self.current_monitor < 0:
            return
        idx = self.power_combo.current()
        if idx >= 0:
            code = self._power_data[idx][0]
            if code in (0x04, 0x05):
                if not messagebox.askyesno("确认", f"确定要将显示器设为 {POWER_MODE_NAMES.get(code, '')} 吗？"):
                    return
            self._set_vcp_direct(0xD6, code)

    def _apply_display_mode(self):
        if self.current_monitor < 0:
            return
        idx = self.mode_combo.current()
        if idx >= 0:
            code = self._mode_data[idx][0]
            self._set_vcp_direct(0xDC, code)

    def _apply_color_preset(self):
        if self.current_monitor < 0:
            return
        idx = self.color_preset_combo.current()
        if idx >= 0:
            code = self._color_preset_data[idx][0]
            self._set_vcp_direct(0x14, code)
            self.root.after(500, self._refresh_color_preset)

    def _refresh_color_preset(self):
        val = self.controller.get_vcp(self.current_monitor, 0x14)
        if val:
            name = COLOR_PRESET_NAMES.get(val.current, f"0x{val.current:02X}")
            self.color_preset_current_var.set(name)

    def _factory_reset(self, code: int):
        if self.current_monitor < 0:
            return
        names = VCP_CODES.get(code, ("恢复设置", ""))
        if messagebox.askyesno("确认", f"确定要执行 [{names[0]}] 吗？\n此操作不可撤销！"):
            self._set_vcp_direct(code, 0x01)
            self.root.after(1000, self._refresh_current)

    # ── 高级操作 ──────────────────────────────────────────────────────────────

    def _raw_read(self):
        if self.current_monitor < 0:
            return
        try:
            code = int(self.raw_vcp_var.get(), 16)
        except ValueError:
            self.raw_result_var.set("VCP 码格式错误，请输入十六进制值")
            return
        val = self.controller.get_vcp(self.current_monitor, code)
        if val:
            names = VCP_CODES.get(code, ("Unknown", "Unknown"))
            self.raw_result_var.set(
                f"0x{code:02X} {names[0]}  |  "
                f"Current: {val.current} (0x{val.current:04X})  |  "
                f"Max: {val.maximum} (0x{val.maximum:04X})"
            )
            self._log(f"读取 VCP 0x{code:02X}: current={val.current}, max={val.maximum}")
        else:
            self.raw_result_var.set(f"VCP 0x{code:02X}: 读取失败")
            self._log(f"读取 VCP 0x{code:02X} 失败")

    def _raw_write(self):
        if self.current_monitor < 0:
            return
        try:
            code = int(self.raw_vcp_var.get(), 16)
        except ValueError:
            self.raw_result_var.set("VCP 码格式错误")
            return
        try:
            value = int(self.raw_value_var.get())
        except ValueError:
            self.raw_result_var.set("值格式错误，请输入十进制数字")
            return
        if messagebox.askyesno("确认写入", f"确定要将 VCP 0x{code:02X} 设置为 {value} 吗？"):
            if self.controller.set_vcp(self.current_monitor, code, value):
                self.raw_result_var.set(f"VCP 0x{code:02X} → {value}  OK")
                self._log(f"写入 VCP 0x{code:02X} = {value}")
            else:
                self.raw_result_var.set(f"VCP 0x{code:02X} 写入失败")
                self._log(f"写入 VCP 0x{code:02X} 失败")

    def _scan_all_vcp(self):
        if self.current_monitor < 0:
            return
        self._log("正在扫描 VCP 功能...")
        self.status_var.set("  Scanning...")

        results = self.controller.scan_vcp(self.current_monitor)
        lines = [f"{'Code':<8} {'Name':<28} {'Current':>8} {'Max':>8}\n{'─'*56}"]
        for code, val in sorted(results.items()):
            lines.append(f"0x{code:02X}     {val.name_cn:<26} {val.current:>8} {val.maximum:>8}")

        self._set_scan_text("\n".join(lines))
        self._log(f"扫描完成, 发现 {len(results)} 个支持的 VCP 功能")
        self.status_var.set(f"  Scan done: {len(results)} features")

    def _get_capabilities(self):
        if self.current_monitor < 0:
            return
        self._log("正在获取能力字符串...")
        caps = self.controller.get_capabilities(self.current_monitor)
        if caps:
            self._set_scan_text(f"Capabilities String ({len(caps)} bytes):\n\n{caps}")
            self._log(f"获取到能力字符串 ({len(caps)} 字节)")
        else:
            self._set_scan_text("获取能力字符串失败")
            self._log("获取能力字符串失败")

    # ── 联系方式动态变色 ───────────────────────────────────────────────────────

    def _animate_contact(self):
        self._contact_ci = (self._contact_ci + 1) % len(self._contact_colors)
        self._contact_label.config(fg=self._contact_colors[self._contact_ci])
        self.root.after(800, self._animate_contact)

    # ── 关闭 ──────────────────────────────────────────────────────────────────

    def _on_close(self):
        self.controller.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    window = MonitorControlWindow()
    window.run()


if __name__ == "__main__":
    main()
