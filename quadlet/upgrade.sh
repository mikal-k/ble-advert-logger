#!/usr/bin/env bash
# Upgrade an existing rootful v0.1 Quadlet installation from the repo root.
set -euo pipefail
cd "$(dirname "$0")/.."
sensor=${1:?Pass first SwitchBot MAC address}
name=ble-advert-logger
image=localhost/$name:0.2.0
unit=/etc/containers/systemd/$name.container
timer=/etc/systemd/system/$name.timer
helper=/usr/local/bin/ble-advert-temperature
config=/etc/$name/config.yml
data=/var/lib/$name
[[ $EUID == 0 && -f $unit && -f $helper && -f $config && -d $data && ! -e $timer ]] ||
    { echo "Expected root and an existing v0.1 Quadlet without installed timer"; exit 1; }
systemctl is-active --quiet "$name.service" || { echo "Old service is not active"; exit 1; }
backup=$(mktemp -d /var/backups-ble-XXXXXXXX)
echo "Backup: $backup"
cp -a "$unit" "$helper" "$config" "$backup/"
podman build -t "$image" .
podman run --rm --entrypoint python -v "$PWD/tests:/app/tests:ro" \
    -v "$PWD/contrib:/app/contrib:ro" --security-opt label=disable \
    "$image" -B -m unittest discover -s tests -v
# Keep local addresses out of the Git tree. Only change the deployed YAML.
podman run --rm -i --entrypoint python --security-opt label=disable \
    -v "$config:/old.yml:ro" "$image" - "$sensor" > "$backup/new.yml" <<'PY'
import sys, yaml
cfg = yaml.safe_load(open("/old.yml"))
devices = cfg.get("devices") or {}
if not devices:
    raise SystemExit("Missing old devices")
for device in devices.values():
    device.setdefault("type", "standard")
mac = sys.argv[1].upper()
if mac in {k.upper() for k in devices}:
    raise SystemExit("SwitchBot already configured")
devices[mac] = {"label": "switchbot_1", "type": "switchbot"}
print(yaml.safe_dump(dict(adapter=cfg.get("adapter") or "hci0",
    devices=devices, log=dict(latest_path="/data/latest.json", jsonl_path=None))))
PY
cat "$backup/new.yml"
mkdir "$backup/probe"
timeout -k 5 50 podman run --rm --security-opt label=disable \
    -v /run/dbus/system_bus_socket:/run/dbus/system_bus_socket:ro \
    -v "$backup/new.yml:/config/config.yml:ro" -v "$backup/probe:/data" "$image"
cat "$backup/probe/latest.json"
echo
cat >"$backup/rollback.sh" <<'SH'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
systemctl disable --now ble-advert-logger.timer || true
systemctl stop ble-advert-logger.service || true
rm -f /etc/systemd/system/ble-advert-logger.timer
cp -a ble-advert-logger.container /etc/containers/systemd/
cp -a config.yml /etc/ble-advert-logger/
cp -a ble-advert-temperature /usr/local/bin/
if test -f latest.json; then cp -a latest.json /var/lib/ble-advert-logger/; fi
systemctl daemon-reload
systemctl start ble-advert-logger.service
SH
echo "Rollback: sudo bash $backup/rollback.sh"
systemctl stop "$name.service"
trap 'bash "$backup/rollback.sh"' ERR
if test -f "$data/latest.json"; then cp -a "$data/latest.json" "$backup/"; fi
install -m 0644 quadlet/$name.container "$unit"
install -m 0644 quadlet/$name.timer "$timer"
install -m 0755 contrib/zabbix/ble-advert-metric "$helper"
cat "$backup/new.yml" > "$config"
restorecon "$unit" "$timer" "$helper" "$config"
systemctl daemon-reload
test "$(systemctl show -p Type --value "$name.service")" = oneshot
systemctl start "$name.service"
systemctl enable --now "$name.timer"
trap - ERR
systemctl list-timers "$name.timer"
cat "$data/latest.json"
echo
