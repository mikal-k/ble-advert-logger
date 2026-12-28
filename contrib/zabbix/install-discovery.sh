#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sudo -u zabbix /usr/bin/python3 -c 'import yaml; open("/etc/ble-advert-logger/config.yml").close()'
sudo install -m 755 ble-discovery /usr/local/bin/ble-discovery
sudo install -m 644 ble-discovery.conf /etc/zabbix/zabbix_agent2.d/ble-discovery.conf
sudo restorecon /usr/local/bin/ble-discovery /etc/zabbix/zabbix_agent2.d/ble-discovery.conf
sudo zabbix_agent2 -T
sudo zabbix_agent2 -R userparameter_reload
for type in standard switchbot; do
    sudo -u zabbix zabbix_agent2 -t "ble.discovery.$type"
done
