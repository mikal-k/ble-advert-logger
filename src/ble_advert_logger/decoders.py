TEMPERATURE = "00002a6e-0000-1000-8000-00805f9b34fb"
SWITCHBOT = "0000fd3d-0000-1000-8000-00805f9b34fb"


def decode(kind, mac, adv):
    services = adv.service_data or {}
    result = {}
    if kind == "standard":
        raw = services.get(TEMPERATURE, b"")
        if len(raw) >= 2:
            result["temperature_c"] = int.from_bytes(raw[:2], "little", signed=True) / 100
        return result

    # Outdoor Meter W3400010. Bleak strips company ID and service UUID.
    raw = (adv.manufacturer_data or {}).get(0x0969, b"")
    if len(raw) == 12 and raw[:6] == bytes.fromhex(mac.replace(":", "")):
        decimal = raw[8] & 15
        whole = raw[9] & 127
        humidity = raw[10] & 127
        if decimal <= 9:
            result["temperature_c"] = (whole + decimal / 10) * (1 if raw[9] & 128 else -1)
        if humidity <= 100:
            result["humidity_pct"] = humidity
    rsp = services.get(SWITCHBOT, b"")
    if len(rsp) == 3 and (rsp[0] & 127) in (0x77, 0x57):
        battery = rsp[2] & 127
        if battery <= 100:
            result["battery_pct"] = battery
    return result
