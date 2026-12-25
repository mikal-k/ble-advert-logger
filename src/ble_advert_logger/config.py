import re
from pathlib import Path

import yaml


def load_config(path):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    devices = {}
    labels = set()
    for address, info in (cfg.get("devices") or {}).items():
        mac = address.upper()
        label = info.get("label", "")
        if not re.fullmatch(r"(?:[A-F0-9]{2}:){5}[A-F0-9]{2}", mac) or mac in devices:
            raise ValueError(f"Invalid or duplicate address {mac}")
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", label) or label in labels:
            raise ValueError(f"Invalid or duplicate label {label!r}")
        if info.get("type", "standard") not in ("standard", "switchbot"):
            raise ValueError(f"Unknown type for {mac}")
        labels.add(label)
        devices[mac] = info
    if not devices:
        raise ValueError("Configure at least one device")
    cfg["devices"] = devices
    return cfg
