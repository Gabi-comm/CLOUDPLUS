import json
import sys
from netmiko import ConnectHandler

# WRITE, CONNECT, PUSH
#
#   python autowifi.py              # push the config to the AP
#   python autowifi.py --dry-run    # only print the commands, don't connect

### WRITE
# WRITE device information and configurations

# Read json file containing aironet settings
with open('autoAP-temp.json') as file:
    deviceData = json.load(file)

# The monitor number replaces every <M> in the json (10.<M>.10.3, Grafana-<M>)
m = str(deviceData['monitor'])

def fill(value):
    if isinstance(value, str):
        return value.replace('<M>', m)
    if isinstance(value, list):
        return [fill(v) for v in value]
    return value

# parse info from json file
aironet = {k: fill(v) for k, v in deviceData['aironetInfo'].items()}
apConfig = {k: fill(v) for k, v in deviceData['aironetConfig'].items()}


deviceConfig = [
    f'dot11 ssid {apConfig["ssid"]}',
    f' authentication {apConfig["authentication"]}',
    f' authentication key-management {apConfig["key-man"]}',
    f' wpa-psk ascii 0 {apConfig["wifi-pass"]}',
    ' guest-mode',
    'exit',
]
for radio in apConfig['radios']:
    deviceConfig += [
        f'interface {radio}',
        f' encryption mode ciphers {apConfig["encr-mod"]}',
        f' ssid {apConfig["ssid"]}',
        ' no shutdown',
        'exit',
    ]

if '--dry-run' in sys.argv:
    print(f'# AP {aironet["host"]}')
    print('configure terminal')
    print('\n'.join(deviceConfig))
    print('end')
    sys.exit(0)

### CONNECT
# Connect to the device's CLI
accessAutoAP = ConnectHandler(**aironet)

# use enable command to enter privilege exec mode
accessAutoAP.enable()

### PUSH
# Push configurations through global configuration mode
# (the radios restart and print log messages, so allow extra time)
output = accessAutoAP.send_config_set(deviceConfig, read_timeout=60)

# Print CLI Output on the terminal
print(output)

# Capture the result
showRun = accessAutoAP.send_command('show running-config | section dot11 ssid|interface Dot11Radio')
print(showRun)

# close connection
accessAutoAP.disconnect()

# create a show run output file
with open('show_run_output.txt', 'w') as file:
    file.write(output + '\n\n' + showRun)
