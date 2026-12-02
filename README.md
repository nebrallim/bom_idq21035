# BOM IDQ21035 – Southeast Queensland Warning Sensor

A custom intergration for HomeAssistant which polls and parses in-depth Thunderstorm Warnings for SEQ rather then the generic broad QLD warnings posted to the bom api.

The integration retrieves the official BoM FWO XML product directly from the Bureau's anonymous FTP server, parses the warning information and exposes it as a Home Assistant sensor.

It is designed to provide structured warning information for a Southeast Queensland StormWatch system, including affected areas, warning details, official safety advice and changes to affected areas between updates.

## Features

- Retrieves the official BoM IDQ21035 warning product over anonymous FTP.
- Parses the BoM FWO XML document locally.
- Exposes warning information through a Home Assistant sensor.
- Identifies individual affected council areas.
- Extracts warning descriptions, phenomena and official safety advice.
- Tracks newly added and removed affected areas between successful updates.
- Exposes warning metadata, issue times and expiry times.
- Automatically refreshes every five minutes.
- Uses Home Assistant's `DataUpdateCoordinator` for scheduled updates and sensor data management.

## Data source

The integration retrieves the following official BoM product:

| Property        | Value                                              |
| --------------- | -------------------------------------------------- |
| Provider        | Australian Bureau of Meteorology                   |
| Product ID      | `IDQ21035`                                         |
| Product         | Severe Thunderstorm Warning – Southeast Queensland |
| Format          | BoM FWO XML                                        |
| Protocol        | Anonymous FTP                                      |
| Update interval | 5 minutes                                          |

**Source URL:**

```text
ftp://ftp.bom.gov.au/anon/gen/fwo/IDQ21035.xml
```

The integration retrieves the XML document directly rather than relying on the BoM JSON API or a third-party weather integration.

This allows the integration to process the warning information contained in the original FWO product.

## How it works

The integration uses a coordinator-based architecture to retrieve, process and expose warning data.

### 1. Retrieve the BoM XML document

The integration connects to the BoM anonymous FTP server and retrieves `IDQ21035.xml`.

The download is handled using Python's FTP functionality (`ftplib`) and an in-memory byte stream (`BytesIO`).

The XML is processed in memory rather than being written to a permanent file.

### 2. Parse the warning document

The downloaded XML is parsed to extract the warning information and associated metadata.

The parser identifies the affected areas and creates structured warning records.

Information extracted includes:

- Warning title and type
- Warning phase and status
- Issue and expiry timestamps
- Affected area identifiers
- Affected area names
- Warning descriptions
- Hazard phenomena
- Hazard severity information
- Official BoM safety advice
- Forecast information, where available

The parser also extracts product-level metadata, including the product title, area summary, phenomena summary and next scheduled issue information.

### 3. Process individual affected areas

The integration represents affected areas as individual warning records within the sensor's `warnings` attribute.

For example, a single IDQ21035 product may identify several affected areas:

```yaml
warnings:
  - area_id: QLD_ME008
    area_name: Dalby

  - area_id: QLD_ME010
    area_name: Toowoomba

  - area_id: QLD_ME011
    area_name: Southern Downs
```

These records belong to the same BoM warning product.

The integration uses the BoM area identifiers to distinguish affected areas rather than relying solely on their display names.

This makes it possible to detect when an area is added to or removed from an existing warning.

### 4. Update the Home Assistant sensor

The parsed data is passed to Home Assistant's `DataUpdateCoordinator`.

The coordinator:

- Manages scheduled updates.
- Retrieves the latest BoM XML.
- Processes the warning information.
- Compares affected areas against the previous successful update.
- Makes the latest data available to the sensor entity.

The update interval is configured for five minutes.

### 5. Track changes to affected areas

One of the integration's main features is the ability to identify changes to the geographical coverage of an active warning.

The coordinator maintains an in-memory record of the previously detected affected areas.

It compares the previous and current sets of BoM area identifiers:

```python
previous_ids = set(self._previous_areas)
current_ids = set(current_areas)

added_ids = current_ids - previous_ids
removed_ids = previous_ids - current_ids
```

The resulting changes are exposed through two sensor attributes:

- `added_areas`
- `removed_areas`

For example, if a warning initially affects Toowoomba and Southern Downs, and a later update adds Dalby:

```yaml
added_areas:
  - area_id: QLD_ME008
    name: Dalby

removed_areas: []
```

If an area is removed from the warning, it is recorded under `removed_areas`.

The comparison is based on area IDs, not the total number of affected areas. This means the integration can detect an area being replaced even when the total area count remains unchanged.

**Initialisation behaviour**

On the first successful update after the coordinator starts, the current affected areas are recorded as the baseline.

No areas are reported as newly added or removed during this initial update.

This prevents existing warnings from being incorrectly treated as new geographical changes after a Home Assistant restart.

The previous-area tracking is maintained in memory and is therefore reset when the integration is restarted.

## Home Assistant entity

The integration exposes the following sensor:

```text
sensor.bom_southeast_queensland_warnings
```

### Sensor state

The sensor state indicates whether an active warning is present:

| State         | Meaning                                                                 |
| ------------- | ----------------------------------------------------------------------- |
| `1`           | At least one active warning is present                                  |
| `0`           | No active warnings are present                                          |
| `unavailable` | The integration cannot successfully retrieve or process the source data |

Cancelled warning records are excluded from the active warning count.

### Sensor attributes

The sensor exposes structured information about the BoM product and its individual warnings.

#### Product-level attributes

| Attribute           | Description                                        |
| ------------------- | -------------------------------------------------- |
| `product_id`        | BoM product identifier (`IDQ21035`)                |
| `product_title`     | Official BoM warning product title                 |
| `area_summary`      | Overall geographical description of the warning    |
| `phenomena_summary` | Summary of the reported weather hazards            |
| `advice`            | Product-level emergency safety advice              |
| `next_issue`        | Information about the next scheduled warning issue |
| `issue_time`        | Product issue timestamp                            |
| `expiry_time`       | Product expiry timestamp                           |
| `product_phase`     | Current BoM product phase                          |
| `product_status`    | Product status                                     |
| `affected_areas`    | List of currently affected areas                   |
| `added_areas`       | Areas added since the previous successful update   |
| `removed_areas`     | Areas removed since the previous successful update |
| `zone_count`        | Number of affected areas                           |
| `warnings`          | Individual warning records                         |
| `source`            | Source FTP URL                                     |
| `attribution`       | BoM data attribution                               |
| `last_updated`      | Time of the last successful data update            |

#### Individual warning attributes

Each item in the `warnings` list represents an affected area and contains information such as:

| Attribute            | Description                                     |
| -------------------- | ----------------------------------------------- |
| `id`                 | Integration-generated warning record identifier |
| `area_id`            | BoM geographical area identifier                |
| `area_name`          | Name of the affected area                       |
| `type`               | Warning type                                    |
| `title`              | Full warning title                              |
| `short_title`        | Short warning title                             |
| `state`              | Australian state                                |
| `warning_group_type` | Warning grouping classification                 |
| `issue_time`         | Warning issue timestamp                         |
| `expiry_time`        | Warning expiry timestamp                        |
| `phase`              | Warning phase                                   |
| `product_id`         | Associated BoM product ID                       |
| `hazard_type`        | Hazard classification                           |
| `hazard_severity`    | Hazard severity classification                  |
| `hazard_start_time`  | Hazard start timestamp                          |
| `area_summary`       | Geographical warning description                |
| `phenomena`          | Weather phenomena associated with the warning   |
| `advice`             | Official BoM safety advice                      |
| `instructions`       | Safety instructions exposed by the integration  |
| `description`        | Warning description                             |
| `forecast`           | Forecast information, where available           |

The exact contents of individual warning records depend on the information supplied by the BoM XML product.

## Error handling

The integration distinguishes between an unsuccessful retrieval and a successfully retrieved product that contains no active warning.

### No active warning

If the FTP directory listing succeeds but the expected product is absent, the integration treats this as no active warning and reports a sensor state of `0`.

### Retrieval or parsing failure

If the FTP listing, download or XML parsing operation fails, the coordinator raises an update failure.

Home Assistant then marks the sensor unavailable rather than incorrectly reporting that no warnings exist.

This distinction is important because an inability to retrieve warning data should not be interpreted as confirmation that there are no active warnings.

## Installation

Copy the integration directory into the Home Assistant custom components directory.

The expected directory structure is:

```text
config/
└── custom_components/
    └── bom_idq21035/
        ├── __init__.py
        ├── config_flow.py
        ├── coordinator.py
        ├── manifest.json
        └── sensor.py
```

Restart Home Assistant after installing the integration.

### Add the integration

1. Open Home Assistant.
2. Navigate to **Settings → Devices & services**.
3. Select **Add integration**.
4. Search for `BOM IDQ21035`.
5. Select the integration and complete its setup.

The integration uses Home Assistant's UI-based configuration flow rather than requiring a YAML platform configuration.

After setup, the sensor should become available as:

```text
sensor.bom_southeast_queensland_warnings
```

## Using the sensor in automations

The `added_areas` and `removed_areas` attributes allow automations to respond to geographical changes in a warning.

For example, a notification can be triggered when BoM adds new affected areas.

Example template condition:

```jinja2
{{ trigger.to_state.attributes.get('added_areas', []) | length > 0 }}
```

Example notification message:

```jinja2
BOM has added newly affected areas to a severe weather warning.

Newly affected areas:
{{ trigger.to_state.attributes.get('added_areas', [])
   | map(attribute='name') | join(', ') }}
```

This can be used with the Home Assistant Companion App to notify users when the geographical coverage of a warning expands.

The integration itself does not send mobile notifications or control smart-home devices. Those actions are handled by separate Home Assistant automations.

## Limitations

- The integration is specific to BoM product `IDQ21035`.
- It does not independently retrieve every Queensland weather warning.
- Affected-area change tracking is maintained in memory and resets when the integration restarts.
- The integration relies on the availability of the BoM anonymous FTP service and the continued availability of the product XML.
- A successful retrieval with no active product is treated differently from an FTP or parsing failure.
- Notification delivery, radar processing and smart-home actions are outside the scope of this integration.

## Data attribution

Weather warning data is provided by the Australian Bureau of Meteorology.

Source:

```text
https://www.bom.gov.au/
```

FTP product:

```text
ftp://ftp.bom.gov.au/anon/gen/fwo/IDQ21035.xml
```

---

**Project:** BOM IDQ21035 – Southeast Queensland Warning Sensor  
**Platform:** Home Assistant  
**Provider:** Australian Bureau of Meteorology  
**Product:** Severe Thunderstorm Warning – Southeast Queensland
