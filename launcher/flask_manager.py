from __future__ import annotations

import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

try:
    from launcher.settings import LauncherSettings
    from launcher.utils import run_shell_command
except ModuleNotFoundError:
    import sys
    from pathlib import Path
    _script_dir = Path(__file__).resolve().parent.parent
    if str(_script_dir) not in sys.path:
        sys.path.insert(0, str(_script_dir))
    from launcher.settings import LauncherSettings
    from launcher.utils import run_shell_command


class FlaskManager:
    def __init__(self, settings: LauncherSettings):
        self.settings = settings
        self.process: subprocess.Popen | None = None
        self.started = False

    def _probe(self, url: str, timeout: float = 0.5) -> bool:
        try:
            with urlopen(url, timeout=timeout):
                return True
        except URLError:
            return False
        except Exception:
            return False

    def start(self) -> None:
        if self.process and self.process.poll() is None:
            return

        command = self.settings.launch_command or [sys.executable, str(self.settings.app_root / "app.py"), "--service"]
        self.process = run_shell_command(command, cwd=self.settings.app_root)

    def wait_until_ready(self, timeout: float = 20.0) -> bool:
        end = time.time() + timeout
        url = self.settings.local_url
        while time.time() < end:
            if self.process and self.process.poll() is not None:
                return False
            if self._probe(url):
                self.started = True
                return True
            time.sleep(0.5)
        return False

    def stop(self) -> None:
        if not self.process:
            return

        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
        self.started = False

    @property
    def running(self) -> bool:
        return bool(self.process and self.process.poll() is None)
