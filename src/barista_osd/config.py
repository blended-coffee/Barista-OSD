"""This display's setup, kept in a small file. The API secret lives in the OS keyring instead."""

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

KEYRING_SERVICE = "barista-osd"


def data_dir() -> Path:
    if override := os.environ.get("BARISTA_OSD_HOME"):
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ["LOCALAPPDATA"]) / "BaristaOSD"
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support/BaristaOSD"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "barista-osd"
    base.mkdir(parents=True, exist_ok=True)
    return base


@dataclass
class Settings:
    site_url: str = ""
    api_key: str = ""
    shop_name: str = ""
    pos_profiles: list[str] = field(default_factory=list)  # the ones shown
    all_profiles: list[str] = field(default_factory=list)  # what the site offered when last connected
    sound: bool = True
    dark: bool = True

    @classmethod
    def load(cls, folder: Path) -> "Settings":
        try:
            raw = json.loads((folder / "settings.json").read_text("utf-8"))
            known = {f.name for f in fields(cls)}
            return cls(**{k: v for k, v in raw.items() if k in known})
        except (FileNotFoundError, ValueError, AttributeError):
            return cls()

    def save(self, folder: Path) -> None:
        # Replaced in one step, so that a power cut can't leave half a file.
        tmp = folder / "settings.tmp"
        tmp.write_text(json.dumps(asdict(self), indent=1), "utf-8")
        tmp.replace(folder / "settings.json")


def get_secret(site_url: str, api_key: str) -> str:
    import keyring

    return keyring.get_password(KEYRING_SERVICE, f"{api_key}@{site_url}") or ""


def set_secret(site_url: str, api_key: str, secret: str) -> None:
    import keyring

    keyring.set_password(KEYRING_SERVICE, f"{api_key}@{site_url}", secret)
