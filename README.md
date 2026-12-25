# ble-advert-logger 0.2.0

One active BlueZ scan for all configured sensors, without pairing. The host
runs bluetoothd. A rootful Podman Quadlet uses the host system D-Bus.
The timer schedules a 20-second scan every minute with a 45-second startup
timeout. The container normally disappears between scans.

## Upgrade from 0.1 on Rocky

Review quadlet/upgrade.sh then run sudo bash quadlet/upgrade.sh MAC_ADDRESS.
It expects the old Quadlet, temperature helper, config and active service.
It builds a separate image, runs tests and tries a scan with isolated output.
It retains device labels, rewrites the deployed YAML in the new format and
disables JSONL by default. It backs up the previous installation and prints
a rollback command. Keep the old :latest image. Zabbix agent changes are
separate and must be undone separately. Do not commit local sensor addresses.

## Fresh installation

Use a recent Podman supporting Type=oneshot for .container, systemd, BlueZ
and a BLE adapter. The unit uses SecurityLabelDisable for D-Bus access.
Review this tradeoff before deployment. From the project root run

    sudo podman build -t localhost/ble-advert-logger:0.2.0 .
    sudo mkdir -p /etc/ble-advert-logger /var/lib/ble-advert-logger /etc/containers/systemd
    sudo install -m 0644 config.example.yml /etc/ble-advert-logger/config.yml
    sudoedit /etc/ble-advert-logger/config.yml
    sudo install -m 0644 quadlet/*.container /etc/containers/systemd/
    sudo install -m 0644 quadlet/*.timer /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now ble-advert-logger.timer

Replace example addresses before starting. Use one MAC per device and unique
labels. Type standard reads signed little-endian centidegrees from 0x2A6E.
Type switchbot reads Outdoor Meter temperature and humidity from company
0x0969 and battery from service 0xFD3D. Add more entries with sudoedit.
The next scan reloads the config. All unknown devices are ignored.

## Operations

    sudo systemctl list-timers ble-advert-logger.timer
    sudo journalctl -u ble-advert-logger.service -n 30
    sudo cat /var/lib/ble-advert-logger/latest.json

The service fails when it receives no configured temperatures. Check the
journal for individual missing labels. A new scan runs on the next tick.
There is no automatic restart of host Bluetooth. Increase scan duration and
timeouts together for slow advertisers. A silent sensor and an unchanged
measurement from a sensor that keeps transmitting are different faults.

The atomic latest.json snapshot uses one key per MAC and metric. Each row
keeps its own seen_epoch (host receipt time, not sensor sample time). BlueZ
may include cached fields. A missing field keeps its old timestamp. Old
0.1 keys are dropped on first write. Optional JSONL logs the last reading
per field per scan. Install contrib/logrotate.conf in /etc/logrotate.d/
if using the example events.jsonl path.

## Zabbix

Install contrib/zabbix/ble-advert-metric as /usr/local/bin/ble-advert-temperature
(mode 0755). Keep the existing ble.temp[*] UserParameter. Install the additional
definitions from contrib/zabbix/userparameters.conf in the active agent Include
directory and restart the agent. Verify agent access to latest.json. On fresh
installs enable the commented temperature definition exactly once.

Create numeric items ble.temp[label] (float), ble.age[label] (seconds),
ble.rssi[label] (float, dBm) and for Outdoor Meter ble.humidity[label] and
ble.battery[label] (percent). Poll once a minute. Age tracks temperature.
Use age > 300 or nodata on age for 5 minutes to catch absent sensors.
Stale or missing values produce no numeric result and can mark the item
unsupported. Battery expires after 24 hours, other readings after 300 seconds.
No Zabbix server configuration is changed automatically.

## Tests

With Python and PyYAML installed, run

    PYTHONPATH=src python3 -m unittest discover -s tests -v
