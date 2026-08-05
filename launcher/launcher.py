from __future__ import annotations

import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

try:
    from launcher.browser import BrowserController
    from launcher.flask_manager import FlaskManager
    from launcher.logger import LauncherLogger
    from launcher.settings import LauncherSettings
    from launcher.updater import UpdateManager
    from launcher.utils import enable_windows_dpi_awareness, format_duration, get_local_ip, open_path
except ModuleNotFoundError:
    # 直接运行脚本时补上包路径
    _script_dir = Path(__file__).resolve().parent.parent
    if str(_script_dir) not in sys.path:
        sys.path.insert(0, str(_script_dir))
    from launcher.browser import BrowserController
    from launcher.flask_manager import FlaskManager
    from launcher.logger import LauncherLogger
    from launcher.settings import LauncherSettings
    from launcher.updater import UpdateManager
    from launcher.utils import enable_windows_dpi_awareness, format_duration, get_local_ip, open_path


class LauncherApp:
    def __init__(self, settings: LauncherSettings | None = None):
        self.settings = settings or LauncherSettings.load()
        self.logger = LauncherLogger(self.settings.log_dir_resolved, self.settings.max_log_lines)
        self.browser = BrowserController()
        self.flask = FlaskManager(self.settings)
        self.updater = UpdateManager()
        self.start_time: float | None = None
        self.current_task = "等待用户上传 Excel"
        self.recent_file = "未处理"
        self._build_ui()

    def _build_ui(self) -> None:
        enable_windows_dpi_awareness()
        self.root = tk.Tk()
        self.root.title(f"{self.settings.app_name} - Launcher")
        self.root.geometry(f"{self.settings.window_width}x{self.settings.window_height}")
        self.root.minsize(self.settings.window_width, self.settings.window_height)
        self.root.configure(bg="#edf2f8")
        self.root.option_add("*Font", ("Segoe UI", 10))
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        style = ttk.Style(self.root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("Top.TFrame", background="#edf2f8")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("Title.TLabel", background="#edf2f8", foreground="#102033", font=("Segoe UI Semibold", 19, "bold"))
        style.configure("SubTitle.TLabel", background="#edf2f8", foreground="#65758c", font=("Segoe UI", 10))
        style.configure("Section.TLabel", background="#ffffff", foreground="#102033", font=("Segoe UI Semibold", 11, "bold"))
        style.configure("Value.TLabel", background="#ffffff", foreground="#1d2b3a", font=("Segoe UI", 11))
        style.configure("Status.TLabel", background="#15803d", foreground="#ffffff", font=("Segoe UI Semibold", 10, "bold"), padding=(12, 6))
        style.configure("Action.TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.map("Action.TButton", relief=[("pressed", "sunken"), ("!pressed", "raised")])

        self._create_layout()
        self.logger.subscribe(self._append_log_line)

    def _create_layout(self) -> None:
        accent = tk.Frame(self.root, bg="#2563eb", height=4, bd=0, highlightthickness=0)
        accent.pack(fill="x")

        header = ttk.Frame(self.root, style="Top.TFrame", padding=(22, 18, 22, 10))
        header.pack(fill="x")

        header_left = ttk.Frame(header, style="Top.TFrame")
        header_left.pack(side="left", fill="x", expand=True)
        logo = tk.Label(header_left, text="◻", bg="#edf2f8", fg="#2563eb", font=("Segoe UI", 22, "bold"))
        logo.pack(side="left", padx=(0, 12))
        text_area = ttk.Frame(header_left, style="Top.TFrame")
        text_area.pack(side="left")
        ttk.Label(text_area, text=self.settings.app_name, style="Title.TLabel").pack(anchor="w")
        ttk.Label(text_area, text=f"Version {self.settings.version} · Windows Dashboard", style="SubTitle.TLabel").pack(anchor="w", pady=(4, 0))

        self.status_pill = ttk.Label(header, text="🟢 服务运行中", style="Status.TLabel")
        self.status_pill.pack(side="right")

        body = ttk.Frame(self.root, style="Top.TFrame", padding=(22, 8, 22, 10))
        body.pack(fill="both", expand=True)

        cards = ttk.Frame(body, style="Top.TFrame")
        cards.pack(fill="x")

        self.service_card = self._card(cards)
        self.access_card = self._card(cards)
        self.state_card = self._card(cards)
        self.service_card.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.access_card.pack(side="left", fill="both", expand=True, padx=8)
        self.state_card.pack(side="left", fill="both", expand=True, padx=(8, 0))

        self._build_service_card()
        self._build_access_card()
        self._build_state_card()

        logs_wrap = ttk.Frame(body, style="Top.TFrame", padding=(0, 10, 0, 0))
        logs_wrap.pack(fill="both", expand=True)
        ttk.Label(logs_wrap, text="最近消息", style="SubTitle.TLabel").pack(anchor="w", pady=(0, 6))
        self.log_text = tk.Text(
            logs_wrap,
            height=9,
            wrap="word",
            bg="#ffffff",
            fg="#172433",
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground="#d9e2ef",
            highlightcolor="#2563eb",
            font=("Segoe UI", 10),
            padx=12,
            pady=10,
        )
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")

        toolbar = ttk.Frame(self.root, style="Top.TFrame", padding=(22, 6, 22, 18))
        toolbar.pack(fill="x")
        buttons = [
            ("🌐 打开网页", self.open_web),
            ("📂 打开上传目录", self.open_upload_dir),
            ("📂 打开输出目录", self.open_output_dir),
            ("📄 打开日志目录", self.open_log_dir),
            ("🔄 重启服务", self.restart_service),
            ("🔄 检查更新（预留）", self.check_update),
            ("⚙ 设置（预留）", self.open_settings_stub),
        ]
        for index, (label, command) in enumerate(buttons):
            ttk.Button(toolbar, text=label, style="Action.TButton", command=command).grid(row=0, column=index, padx=(0 if index == 0 else 6, 0), sticky="ew")
            toolbar.grid_columnconfigure(index, weight=1)

    def _card(self, parent: ttk.Frame) -> ttk.Frame:
        frame = tk.Frame(parent, bg="#ffffff", bd=0, highlightthickness=1, highlightbackground="#d9e2ef")
        inner = ttk.Frame(frame, style="Card.TFrame", padding=16)
        inner.pack(fill="both", expand=True)
        frame.inner = inner  # type: ignore[attr-defined]
        return frame

    def _build_service_card(self) -> None:
        inner = self.service_card.inner
        ttk.Label(inner, text="服务状态", style="Section.TLabel").pack(anchor="w")
        self.flask_state_var = tk.StringVar(value="Flask：启动中")
        self.browser_state_var = tk.StringVar(value="浏览器：等待打开")
        self.mode_state_var = tk.StringVar(value=f"当前模式：{self.settings.release_mode}")
        for variable in (self.flask_state_var, self.browser_state_var, self.mode_state_var):
            ttk.Label(inner, textvariable=variable, style="Value.TLabel").pack(anchor="w", pady=(8, 0))

    def _build_access_card(self) -> None:
        inner = self.access_card.inner
        ttk.Label(inner, text="访问地址", style="Section.TLabel").pack(anchor="w")
        ttk.Label(inner, text=f"本机地址：{self.settings.local_url}", style="Value.TLabel").pack(anchor="w", pady=(8, 0))
        self.lan_url_var = tk.StringVar(value=f"局域网地址：http://{get_local_ip()}:{self.settings.flask_port}")
        ttk.Label(inner, textvariable=self.lan_url_var, style="Value.TLabel").pack(anchor="w", pady=(6, 0))
        self.api_preview_var = tk.StringVar(value="接口预览：GET /  ·  GET /health")
        ttk.Label(inner, textvariable=self.api_preview_var, style="Value.TLabel").pack(anchor="w", pady=(6, 0))
        actions = ttk.Frame(inner, style="Card.TFrame")
        actions.pack(anchor="w", pady=(12, 0), fill="x")
        ttk.Button(actions, text="打开浏览器", style="Action.TButton", command=self.open_web).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="复制本机地址", style="Action.TButton", command=self.copy_local_url).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="复制局域网地址", style="Action.TButton", command=self.copy_lan_url).pack(side="left")

    def _build_state_card(self) -> None:
        inner = self.state_card.inner
        ttk.Label(inner, text="当前状态", style="Section.TLabel").pack(anchor="w")
        self.task_var = tk.StringVar(value=f"当前任务：{self.current_task}")
        self.runtime_var = tk.StringVar(value="已运行：00:00:00")
        self.status_var = tk.StringVar(value="服务状态：等待启动")
        self.file_var = tk.StringVar(value=f"最近处理文件：{self.recent_file}")
        for variable in (self.task_var, self.runtime_var, self.status_var, self.file_var):
            ttk.Label(inner, textvariable=variable, style="Value.TLabel").pack(anchor="w", pady=(8, 0))

    def _append_log_line(self, line: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", line + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_runtime(self) -> None:
        if self.start_time is None:
            return
        elapsed = format_duration(time.time() - self.start_time)
        self.runtime_var.set(f"已运行：{elapsed}")
        self.root.after(1000, self._set_runtime)

    def start(self) -> None:
        self.settings.upload_dir_resolved
        self.settings.output_dir_resolved
        self.settings.log_dir_resolved
        self.logger.log("程序启动成功", "SUCCESS")
        self.start_time = time.time()
        self._set_runtime()

        # 尝试启动 Flask（不阻塞 UI）
        self.logger.log("正在启动 Flask 服务", "ACTION")
        self.flask_state_var.set("Flask：启动中")

        def wait_and_launch() -> None:
            self.flask.start()
            ready = self.flask.wait_until_ready()
            if ready:
                self.root.after(0, self._on_service_ready)
            else:
                self.root.after(0, self._on_service_failed)

        threading.Thread(target=wait_and_launch, daemon=True).start()
        self.root.mainloop()

    def _on_service_ready(self) -> None:
        self.flask_state_var.set("Flask：运行中")
        self.browser_state_var.set("浏览器：等待打开")
        self.status_var.set("服务状态：运行中")
        self.logger.log("Flask 服务启动完成", "SUCCESS")
        if self.settings.auto_open_browser:
            self.open_web()

    def _on_service_failed(self) -> None:
        self.flask_state_var.set("Flask：未连接")
        self.browser_state_var.set("浏览器：保持可用")
        self.status_var.set("服务状态：独立预览模式")
        self.status_pill.configure(text="🟠 预览模式")
        self.logger.log("后端未连接，已进入独立预览模式", "WARNING")

    def _copy_to_clipboard(self, text: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def copy_local_url(self) -> None:
        self._copy_to_clipboard(self.settings.local_url)
        self.logger.log("本机地址已复制", "ACTION")

    def copy_lan_url(self) -> None:
        url = f"http://{get_local_ip()}:{self.settings.flask_port}"
        self._copy_to_clipboard(url)
        self.logger.log("局域网地址已复制", "ACTION")

    def open_web(self) -> None:
        if self.flask.running or self.settings.launch_command:
            url = self.settings.local_url
        else:
            url = self.settings.local_url
        if self.browser.open(url):
            self.browser_state_var.set("浏览器：已打开")
            self.logger.log("浏览器已自动打开", "SUCCESS")
        else:
            self.logger.log("浏览器打开失败", "ERROR")

    def open_upload_dir(self) -> None:
        open_path(self.settings.upload_dir_resolved)
        self.logger.log("上传目录已打开", "ACTION")

    def open_output_dir(self) -> None:
        open_path(self.settings.output_dir_resolved)
        self.logger.log("输出目录已打开", "ACTION")

    def open_log_dir(self) -> None:
        open_path(self.settings.log_dir_resolved)
        self.logger.log("日志目录已打开", "ACTION")

    def restart_service(self) -> None:
        self.logger.log("正在重启服务", "ACTION")
        self.flask.stop()
        self.flask.start()
        self.logger.log("服务重启命令已发送", "ACTION")

    def check_update(self) -> None:
        self.logger.log(self.updater.check_for_updates())

    def open_settings_stub(self) -> None:
        self.logger.log("设置功能预留", "SYSTEM")

    def close(self) -> None:
        self.logger.log("正在关闭 Launcher", "ACTION")
        self.flask.stop()
        self.root.destroy()


def main() -> None:
    app = LauncherApp()
    app.start()


if __name__ == "__main__":
    main()
