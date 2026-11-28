## Virtual Triggers {#virtual-trigger}

Each of the **27** internal triggers has a corresponding externally controllable **vTrigger**, set through MQTT or the [REST API](restapi.md#5-vtrigger-post). Each vTrigger contributes its Boolean state (**0/1**) to the matching internal trigger.

### State Persistence {#zustands-speicherung}

Two ways preserve state across a reboot:

1. Publish MQTT trigger commands with **retain**. When the BSC reconnects, the broker restores the last published state.
2. Mark individual vTriggers persistent in the BSC's [System / MQTT settings](settings_bsc.md#mqtt).

### MQTT Example {#mqtt-beispiel}

vTriggers are not initially visible in tools such as MQTT Explorer; they appear after being set externally.

#### MQTT Address {#adresse-der-vtrigger-in-mqtt}

```text
{Device Name}/input/vtrigger/{Trigger Number}
```

**Device Name** is **MQTT Device Name** from System settings. **Trigger Number** is **1–27**.

#### Payload {#zu-sendende-payload}

**0** = trigger low; **1** = trigger high.

## Home Assistant Auto-Discovery {#home-assistant-auto-discovery}

The BSC includes **built-in Home Assistant auto-discovery**: at the press of a button, it creates entities for known values in Home Assistant automatically, so manual YAML maintenance is no longer necessary.

```bsc-settings
version: v010
file: mqtt.json
profile: off
label: Home Assistant
```

### Settings {#einstellungen}

- **Home Assistant Discovery Prefix:** Discovery topic prefix used by Home Assistant, default `homeassistant`. It must match the discovery prefix configured in Home Assistant.
- **Update discovery automatically:** If enabled, the BSC checks after connecting to the MQTT broker and after saving discovery-relevant settings whether the discovery configuration has changed. The discovery messages are republished automatically only when it has changed. The option is disabled by default; no automatic updates are triggered then.

### Generated entities {#erzeugte-entities}

Discovery respects the MQTT filters: No entities are created for values and devices that are not enabled via **Data Devices**, **Group Devices**, or **Other data**. Entities that are no longer required are removed on the next successful run. The entity list also depends on the detected device capabilities, the configured cell count, and the reported temperature sensors.

The entities are assigned to the BSC device in Home Assistant; the device name comes from **MQTT Device Name**. The availability topic is `{MQTT Topic Name}/status` with `online`/`offline`.

### Status table {#status-tabelle}

The status table in the web interface shows the latest state of auto-discovery:

| Column | Meaning |
|---|---|
| **Status** | State of the last run: `Idle`, `Running`, `Complete`, or `Failed`. |
| **Automatic** | Whether automatic updating is enabled: `on` or `off`. |
| **Last check** | Result of the last configuration check: `current`, `outdated`, or `unknown`, plus the age. An age above 30 days is shown as `>30 T`. |
| **Result** | Number of published, deleted, and failed entities from the last run. |
| **Error** | Error message from the last run, or `-` if no error occurred. |

### Manual publishing {#manuelles-senden}

The **Send HA Discovery** button publishes the discovery messages manually to Home Assistant while an MQTT connection exists. The button works regardless of the **Update discovery automatically** option.

!!! note "Manual Setup Remains Available"
    The YAML method below remains useful for special cases and customisations. Built-in discovery is recommended for standard integration.

## MQTT Filters {#mqtt-filter}

Select what is published to reduce unnecessary traffic and keep topics manageable.

### Data Devices {#data-devices}

```bsc-settings
version: v010
file: mqtt.json
profile: off
label: Data Devices
```

- **Send Data Devices:** Enabled by default.
- **Data Devices selection:** Devices to publish.
- **Data classes:** All **8** enabled by default: total voltage/current, SoC and FET state; cell voltages; other cell data; balancing data/status; errors/warnings; temperatures; capacity/energy/statistics; further status values.

The `valid` and `maintenance` topics are **always published**, regardless of class selection.

**Contents of the data classes**

The table lists the possible topics per class. Not every BMS or device type provides all of these values; what is actually published depends on the device capabilities. For example, `cellResistance` is provided only by the JK Inverter BMS, and `temperature32` appears only on devices with extended temperature sensors. For Group Devices, only the values available for the respective group are published. `<n>` is the respective cell, sensor, or channel index.

| Data class | Included MQTT topics |
|---|---|
| Total voltage/current, SoC, FET state | `totalVoltage`, `totalCurrent`, `SoC`, `stateCharge`, `stateDischarge` |
| Cell voltages | `cellVoltage/<n>` |
| Other cell data | `cellVoltageMax`, `maxCell`, `cellVoltageMin`, `minCell`, `maxCellDifferenceVoltage`, `cellResistance/<n>` |
| Balancing data (including balancing status) | `balancingActive`, `balancingCurrent`, `BalanceStatus` |
| Errors, Warnings | `errors`, `warnings` |
| Temperatures | `temperature/<n>`, `temperature32/<n>` |
| Capacity/energy/statistics | `BalanceCapacity`, `FullCapacity`, `Cycle`, `CycleCapacity`, `ChargedEnergy`, `DischargedEnergy`, `power`, `timeToGo`, `totalVoltMin`, `totalVoltMax`, `timeSinceFull`, `SocSyncCount`, `totalVoltMinCount`, `totalVoltMaxCount`, `amountDchEnergy`, `amountChEnergy` |
| Further status values | `heating`, `heatingCurrent` (currently JK Inverter BMS only) |

### Group Devices {#group-devices}

```bsc-settings
version: v010
file: mqtt.json
profile: off
label: Group Devices
```

Same structure: enable publishing, select groups and data classes. Relevant only when [group devices](settings_bsc_group-devices.md#group-devices-batterie-gruppen) are enabled.

### Other Data {#weitere-daten}

```bsc-settings
version: v010
file: mqtt.json
profile: off
label: Weitere Daten
```

**OneWire**, **Inverter**, **Trigger** and **System** are enabled by default. System includes free heap and task states. **Cell voltage drop (Debug)** publishes diagnostics from cell-voltage-during-charging monitoring and is **off by default**.

## MQTT with Home Assistant {#mqtt-in-verbindung-mit-home-assistant}

### Integration {#integration}

For maintainable `configuration.yaml`, use separate MQTT configuration files, for example one per device.

!!! note "Usually Unnecessary with Discovery"
    Built-in [auto-discovery](#home-assistant-auto-discovery) normally replaces manual configuration.

Add to Home Assistant's `config/configuration.yaml`:

```yaml
mqtt:
  - sensor: !include_dir_merge_list mqtts/
```

Create the `mqtts` directory manually and put the individual `.yaml` files there. Home Assistant reads them at startup.

![MQTT configuration files](img/mqtt/mqtt_files.png)

#### Example Configurations {#beispielkonfigurationen}

Examples cover internal BSC values, BMS, inverter and NEEY balancer.

##### Adapting the Files {#konfiguration-anpassen}

Rename downloaded `.txt` files to `.yaml` for use with Home Assistant.

###### Data Devices {#datadevices}

Replace `{DataDeviceName}` with the configured plain-text name from BSC data-device mapping.

###### Unique IDs {#uniqueid}

Assign a unique ID to each sensor. You can generate UUID version 1 at <https://www.uuidgenerator.net/version1>. Alternatively, use Home Assistant's Visual Studio Code Server add-on, or VS Code with **UUID Generator by netcorext**:

- Select placeholder `xxxxx-xxx-xxx-xxx-xxxxx`.
- Right-click **Change All Occurrences**.

![Select occurrences](img/mqtt/mqtt_uuid_generator.jpg)

- Right-click **Generate UUID at Cursor**, then save.

![Generate UUID](img/mqtt/mqtt_uuid_generator_2.jpg)
![UUID result](img/mqtt/mqtt_uuid_generator_3.jpg)

##### Files {#dateien}

- [BSC Internal](files/mqtt_internal.txt)
- [BSC Inverter](files/mqtt_inverter.txt)
- [BSC BMS Data Device](files/bsc_bms_datadevice.txt)
- [BSC NEEY1 BLE](files/mqtt_neey1_ble.txt)

#### Moving Existing MQTT Configuration {#vorhandene-mqtt-konfiguration-in-neuem-verzeichnis-integrieren}

Move an existing dedicated `mqtt.yaml` from the configuration root into `mqtts`. Remove its top-level `sensor:` key and shift the remaining definitions one indentation level left.

```yaml
- state_topic: bsc/inverter/chargeCurrentSoll
  name: DC charging current setpoint
  unique_id: xxxxx-xxx-xxx-xxx-xxxxxxx
  state_class: measurement
  device_class: current
  icon: mdi:current-dc
  unit_of_measurement: "A"
  device:
    identifiers: ["BSC-Inverter"]
    manufacturer: "BSC"
    model: "BSC"
    name: "BSC-Inverter"

- state_topic: bsc/inverter/dischargeCurrentSoll
  name: DC discharging current setpoint
  unique_id: xxxxx-xxx-xxx-xxx-xxxxxxx
  state_class: measurement
  device_class: current
  icon: mdi:current-dc
  unit_of_measurement: "A"
  device:
    identifiers: ["BSC-Inverter"]
    manufacturer: "BSC"
    model: "BSC"
    name: "BSC-Inverter"
```

#### Creating a vTrigger Switch {#generieren-eines-vtrigger-schalters}

Add this example to Home Assistant's `configuration.yaml`, adapting it to your system. It controls **vTrigger 1**:

```yaml
mqtt:
  - switch:
      unique_id: xxxxx-xxx-xxx-xxx-xxxxxxx
      name: "BSC Autobalance"
      state_topic: "bsc/trigger/1"
      command_topic: "bsc/input/vtrigger/1"
      payload_on: "1"
      payload_off: "0"
      state_on: "1"
      state_off: "0"
      qos: 0
      retain: false
      optimistic: false
```

The switch displays **internal trigger 1** state. To display the **vTrigger** state instead, replace `trigger` with `vtrigger` in `state_topic`.

#### Useful Tools {#nutzliche-tools}

[Automatic BSC MQTT discovery for Home Assistant](https://github.com/dominikfe/ha_bsc_discovery_automation).