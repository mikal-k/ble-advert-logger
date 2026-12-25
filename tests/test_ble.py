import json
import runpy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ble_advert_logger.decoders import TEMPERATURE, SWITCHBOT, decode
from ble_advert_logger.main import collect, save

read = runpy.run_path("contrib/zabbix/ble-advert-metric")["read_metric"]
mac = "C0:00:00:00:00:02"


def advert(suffix="", service=None):
    data = {0x0969: bytes.fromhex("c00000000002" + suffix)} if suffix else {}
    return SimpleNamespace(manufacturer_data=data, service_data=service or {}, rssi=-45)


class TestBLE(unittest.TestCase):
    def test_switchbot(self):
        for raw, t, h in [("07020594a200", 20.5, 34), ("0b0e0292a100", 18.2, 33),
                          ("150e0192aa00", 18.1, 42), ("150e0102aa00", -2.1, 42)]:
            self.assertEqual(decode("switchbot", mac, advert(raw)),
                             dict(temperature_c=t, humidity_pct=h))

    def test_standard(self):
        adv = advert(service={TEMPERATURE: bytes.fromhex("aa07")})
        self.assertEqual(decode("standard", mac, adv), dict(temperature_c=19.62))

    def test_bad(self):
        self.assertEqual(decode("switchbot", mac, advert("00", {SWITCHBOT: b""})), {})

    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "latest.json"
            devices = {mac: dict(label="a", type="switchbot")}
            cfg = dict(devices=devices, log=dict(latest_path=str(path)))
            device = SimpleNamespace(address=mac)
            for ts, adv in [(1, advert(service={SWITCHBOT: bytes.fromhex("77c0e4")})),
                            (400, advert("150e0192aa00"))]:
                pending = {}
                with patch("time.time", return_value=ts):
                    collect(devices, pending, device, adv)
                save(cfg, pending)
            save(cfg, {})
            data = json.loads(path.read_text())
            self.assertEqual(read(data, "a", "battery", 401), 100)
            self.assertEqual(read(data, "a", "age", 750), 350)
            self.assertEqual(read(data, "a", "temp", 401), 18.1)
            with self.assertRaises(ValueError):
                read(data, "a", "temp", 750)
            with self.assertRaises(ValueError):
                read(data, "a", "battery", 86402)

    def test_missing(self):
        with self.assertRaises(ValueError):
            read({}, "missing", "age", 1)
