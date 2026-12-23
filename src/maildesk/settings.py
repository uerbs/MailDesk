"""App preferences: sending pace, daily limit, theme and language."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from .store import read_json, write_json


@dataclass
class Settings:
    pause_seconds: float = 2.0
    pause_min_seconds: float = 2.0
    pause_max_seconds: float = 2.0
    daily_limit: int = 400
    theme: str = "light"  # light | dark
    language: str = "en"  # en | ar

    pause_unit: str = "seconds"
    window_start: str = "00:00"
    window_end: str = "23:59"
    allowed_weekdays: list[int] = None
    campaign_start_date: str = ""
    campaign_end_date: str = ""
    repeat_enabled: bool = False
    repeat_interval: int = 7
    repeat_unit: str = "days"
    repeat_rounds: int = 1

    def clean(self) -> Settings:
        if self.allowed_weekdays is None:
            self.allowed_weekdays = [0, 1, 2, 3, 4, 5, 6]
        self.allowed_weekdays = sorted({int(x) for x in self.allowed_weekdays if 0 <= int(x) <= 6}) or list(range(7))
        for attr, default in (("window_start", "00:00"), ("window_end", "23:59")):
            value = getattr(self, attr)
            try:
                hour, minute = (int(x) for x in str(value).split(":", 1))
                if not (0 <= hour <= 23 and 0 <= minute <= 59): raise ValueError
                setattr(self, attr, f"{hour:02d}:{minute:02d}")
            except (ValueError, TypeError):
                setattr(self, attr, default)
        self.repeat_interval = max(1, int(self.repeat_interval))
        self.repeat_unit = "hours" if self.repeat_unit == "hours" else "days"
        self.repeat_rounds = max(0, int(self.repeat_rounds))
        self.pause_unit = "minutes" if self.pause_unit == "minutes" else "seconds"
        self.pause_seconds = max(0.0, float(self.pause_seconds))
        if self.pause_seconds == float("inf"):
            self.pause_seconds = 2.0
        self.pause_min_seconds = max(0.0, float(getattr(self, "pause_min_seconds", self.pause_seconds)))
        self.pause_max_seconds = max(self.pause_min_seconds, float(getattr(self, "pause_max_seconds", self.pause_seconds)))
        self.daily_limit = min(max(int(self.daily_limit), 1), 10_000)
        self.theme = self.theme if self.theme in ("light", "dark") else "light"
        # Keep this in sync with ui.i18n.LANGUAGES. Unsupported languages
        # previously appeared in the selector but silently remained English.
        self.language = self.language if self.language in ("en", "pt_BR", "ar", "es", "fr", "it", "de", "nl", "ru", "ja", "zh", "tr") else "en"
        return self


def load_settings(path: Path) -> Settings:
    raw = read_json(path, {})
    fields = Settings.__dataclass_fields__
    try:
        settings = Settings(**{k: v for k, v in raw.items() if k in fields}) if isinstance(raw, dict) else Settings()
        return settings.clean()
    except (TypeError, ValueError):
        return Settings()


def save_settings(path: Path, settings: Settings) -> None:
    write_json(path, asdict(settings.clean()))
