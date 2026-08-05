from __future__ import annotations

import webbrowser


class BrowserController:
    def __init__(self) -> None:
        self.is_open = False

    def open(self, url: str) -> bool:
        try:
            webbrowser.open(url, new=1, autoraise=True)
            self.is_open = True
            return True
        except Exception:
            return False
