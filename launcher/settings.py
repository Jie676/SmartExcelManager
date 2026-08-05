from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    from launcher.utils import ensure_directory, project_root
except ModuleNotFoundError:
    import sys
    from pathlib import Path
    _script_dir = Path(__file__).resolve().parent.parent
    if str(_script_dir) not in sys.path:
        sys.path.insert(0, str(_script_dir))
    from launcher.utils import ensure_directory, project_root


@dataclass
class LauncherSettings:
    app_name: str = "Excel 自动整理助手"
    version: str = "1.0.0"
    release_mode: str = "Release"
    flask_host: str = "127.0.0.1"
    flask_port: int = 5002
    auto_open_browser: bool = True
    max_log_lines: int = 50
    window_width: int = 1080
    window_height: int = 620
    app_root: Path = field(default_factory=project_root)
    upload_dir: Path = field(default_factory=lambda: project_root() / "data")
    output_dir: Path = field(default_factory=lambda: project_root() / "data")
    log_dir: Path = field(default_factory=lambda: project_root() / "logs")
    settings_file: Path = field(default_factory=lambda: project_root() / "launcher" / "launcher_settings.json")
    launch_command: list[str] = field(default_factory=list)

    @property
    def local_url(self) -> str:
        return f"http://{self.flask_host}:{self.flask_port}"

    @property
    def upload_dir_resolved(self) -> Path:
        return ensure_directory(self.upload_dir)

    @property
    def output_dir_resolved(self) -> Path:
        return ensure_directory(self.output_dir)

    @property
    def log_dir_resolved(self) -> Path:
        return ensure_directory(self.log_dir)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["app_root"] = str(self.app_root)
        data["upload_dir"] = str(self.upload_dir)
        data["output_dir"] = str(self.output_dir)
        data["log_dir"] = str(self.log_dir)
        data["settings_file"] = str(self.settings_file)
        data["launch_command"] = list(self.launch_command)
        return data

    def save(self) -> None:
        ensure_directory(self.settings_file.parent)
        with open(self.settings_file, "w", encoding="utf-8") as file:
            json.dump(self.to_dict(), file, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls) -> "LauncherSettings":
        base = cls()
        if not base.settings_file.exists():
            if not base.launch_command:
                base.launch_command = ["python", "app.py", "--service"]
            base.save()
            return base

        with open(base.settings_file, "r", encoding="utf-8") as file:
            raw = json.load(file)

        settings = cls()
        settings.app_name = raw.get("app_name", settings.app_name)
        settings.version = raw.get("version", settings.version)
        settings.release_mode = raw.get("release_mode", settings.release_mode)
        settings.flask_host = raw.get("flask_host", settings.flask_host)
        settings.flask_port = int(raw.get("flask_port", settings.flask_port))
        settings.auto_open_browser = bool(raw.get("auto_open_browser", settings.auto_open_browser))
        settings.max_log_lines = int(raw.get("max_log_lines", settings.max_log_lines))
        settings.window_width = int(raw.get("window_width", settings.window_width))
        settings.window_height = int(raw.get("window_height", settings.window_height))
        settings.app_root = Path(raw.get("app_root", str(settings.app_root)))
        settings.upload_dir = Path(raw.get("upload_dir", str(settings.upload_dir)))
        settings.output_dir = Path(raw.get("output_dir", str(settings.output_dir)))
        settings.log_dir = Path(raw.get("log_dir", str(settings.log_dir)))
        settings.settings_file = Path(raw.get("settings_file", str(settings.settings_file)))
        settings.launch_command = raw.get("launch_command", []) or ["python", "app.py", "--service"]
        return settings
