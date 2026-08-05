"""
启动器日志模块
- 桥接统一日志系统与启动器 UI
- 日志写入统一文件，同时推送到启动器界面
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

try:
    from launcher.utils import ensure_directory
except ModuleNotFoundError:
    import sys
    from pathlib import Path
    _script_dir = Path(__file__).resolve().parent.parent
    if str(_script_dir) not in sys.path:
        sys.path.insert(0, str(_script_dir))
    from launcher.utils import ensure_directory

# 导入统一日志
from services.logger import Logger as UnifiedLogger


class LauncherLogger:
    """启动器日志 - 桥接到统一日志系统"""

    def __init__(self, log_dir: Path, max_lines: int = 50):
        self.log_dir = ensure_directory(log_dir)
        self.max_lines = max_lines
        self.log_file = self.log_dir / "launcher.log"
        self._subscribers: list[Callable[[str], None]] = []

    def subscribe(self, callback: Callable[[str], None]) -> None:
        self._subscribers.append(callback)

    def _emit(self, text: str) -> None:
        for callback in list(self._subscribers):
            callback(text)

    def log(self, message: str, level: str = "SYSTEM") -> None:
        """写入统一日志并推送到 UI"""
        UnifiedLogger.system(message) if level == "SYSTEM" else UnifiedLogger.info(message)
        stamp = datetime.now().strftime("%H:%M")
        line = f"{stamp} {message}"
        with open(self.log_file, "a", encoding="utf-8") as file:
            file.write(line + "\n")
        self._emit(line)
        self._emit(line)
        return line

    def extend(self, lines: Iterable[str]) -> None:
        for line in lines:
            self.log(line)

    def snapshot(self) -> list[str]:
        return list(self.messages)
