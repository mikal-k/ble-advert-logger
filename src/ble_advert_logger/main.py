import argparse
import asyncio
import json
import time
from pathlib import Path

from .config import load_config
from .decoders import decode
from .sinks import append_jsonl, atomic_write_json


def collect(devices, pending, device, adv):
    mac = device.address.upper()
    if mac not in devices:
        return
    info = devices[mac]
    values = decode(info.get("type", "standard"), mac, adv)
    if values:
        values["rssi"] = adv.rssi
        now = time.time()
        for metric, value in values.items():
            if value is not None:
                pending[f"{mac} {metric}"] = dict(
                    mac=mac, label=info["label"], seen_epoch=now, **{metric: value}
                )


def save(cfg, pending):
    log = cfg.get("log") or {}
    path = Path(log.get("latest_path", "/data/latest.json"))
    latest = {}
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        for key, row in old.items():
            mac, _, metric = key.partition(" ")
            if (mac in cfg["devices"] and metric in row
                    and metric in ("temperature_c", "humidity_pct", "battery_pct", "rssi")
                    and row.get("label") == cfg["devices"][mac]["label"]):
                latest[key] = row
    latest.update(pending)
    atomic_write_json(path, latest)
    if log.get("jsonl_path"):
        for row in pending.values():
            append_jsonl(log["jsonl_path"], row)


async def run(cfg, duration):
    from bleak import BleakScanner

    devices = cfg["devices"]
    pending = {}

    def callback(device, adv):
        collect(devices, pending, device, adv)

    async with BleakScanner(callback, scanning_mode="active",
                            bluez={"adapter": cfg.get("adapter", "hci0")}):
        await asyncio.sleep(duration)
    save(cfg, pending)
    missing = [info["label"] for mac, info in devices.items()
               if f"{mac} temperature_c" not in pending]
    print(f"Updated {len(pending)} fields. Missing temperatures: {missing}", flush=True)
    return 1 if len(missing) == len(devices) else 0


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="/config/config.yml")
    parser.add_argument("--duration", type=int, default=20)
    args = parser.parse_args()
    if args.duration <= 0:
        parser.error("duration must be positive")
    return asyncio.run(run(load_config(args.config), args.duration))


if __name__ == "__main__":
    raise SystemExit(cli())
