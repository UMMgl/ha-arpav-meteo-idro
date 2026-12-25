<p align="center">
  <img src="https://raw.githubusercontent.com/UMMgl/ha-arpav-meteo-idro/main/custom_components/arpav_meteo_idro/brand/icon.png" alt="" width="80">
</p>

<h1 align="center">ARPAV Meteo e Idro</h1>

<p align="center">
  <strong>Veneto rivers and weather in Home Assistant, straight from ARPAV:<br>
  live water levels against the official alert thresholds, trends, history,<br>
  weather stations, forecasts and METAR. No account, no API key.</strong>
</p>

<p align="center">

[![GitHub Release][releases-shield]][releases]
[![hacs][hacsbadge]][hacs]
[![Quality scale: Silver](https://img.shields.io/badge/HA_quality_scale-Silver-C0C0C0?style=flat-square&logo=homeassistant&logoColor=fff)](docs/quality_scale.md)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/16742/badge)](https://www.bestpractices.dev/projects/16742)
[![License][license-shield]](LICENSE)
[![GitHub Activity][commits-shield]][commits]

</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/UMMgl/ha-arpav-meteo-idro/main/docs/images/bacchiglione_dashboard.png" alt="Example dashboard for the Bacchiglione river: table of the stations with level, alert status, trend and time of the reading, and level charts of each station from upstream to downstream, with the alert thresholds G1-G3 (Italian entity names)" width="900">
  <br><em>The Bacchiglione example dashboard, ready to paste from <a href="examples/README.md">the examples gallery</a>.</em>
</p>

## What you get

**Rivers (hydrometric stations)**

- **Water level of every ARPAV gauge** on a river, refreshed every 5 minutes, one device per station.
- **Alert status against the official thresholds** GUARDIA 1/2/3 (`below_g1` … `above_g3`), plus `stale` and `missing` when the data are old or absent, so automations never act on a dead reading.
- **Trend** (`rising` / `steady` / `falling`) and the level change behind it.
- **Flow** (m³/s) for the stations where ARPAV publishes it.
- **Stations in river order**, from upstream to downstream, for 89 stations on 23 ARPAV water bodies, with the source of each reach; the rivers nearest to your home come first in the setup.
- **History without gaps**: the hourly mean/min/max that ARPAV still publishes are written into the long-term statistics, so outages of Home Assistant are filled in.
- **Ready-made dashboards, map and river schematic** for the Bacchiglione, and a generator for your own river.

**Weather**

- **Current conditions** from the ARPAV weather station you choose, nearest to your home first in the setup (temperature, humidity, wind, rain, radiation, pressure and more, depending on the station).
- **Sky condition computed day and night** from solar radiation, METAR or the forecast, since ARPAV stations do not report it.
- **Twice-daily forecasts** for your ARPAV forecast zone, air quality (PM10, PM2.5, ozone) and an optional METAR aerodrome to complete what the station lacks.

**Built to be trusted**

- Home Assistant **quality scale Silver**, 250+ tests against real Home Assistant in CI, minimum coverage enforced.
- Security checks on every change (CodeQL, bandit, pip-audit, gitleaks, zizmor), signed provenance and SBOM on every release, [OpenSSF Best Practices](https://www.bestpractices.dev/projects/16742) badge.
- Bounded downloads and redirects for every request: at most 5 redirects, each kept on the host of its source (ARPAV or aviationweather.gov), hardened XML parsing. See [SECURITY.md](SECURITY.md).
- English and Italian, following the language of Home Assistant.

## Quick start

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=UMMgl&repository=ha-arpav-meteo-idro&category=integration)
[![Open your Home Assistant instance and start setting up ARPAV Meteo e Idro.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=arpav_meteo_idro)

1. Add the repository to HACS (first button), download **ARPAV Meteo e Idro** and restart Home Assistant.
2. Add the integration (second button) and choose **Hydrometric stations** for a river or **Weather location** for weather. Add it again for more rivers or places.
3. Paste one of the [example dashboards](examples/README.md) to see your river at a glance.

> **Fork notice** – This is a fork of [davidecavestro/arpa-veneto-weather](https://github.com/davidecavestro/arpa-veneto-weather) by Davide Cavestro, who wrote the weather part (© 2024, BSD 3-Clause). The ARPAV **hydrometric stations** part (river water levels, alert thresholds, trend and long-term history) is by Gianluca Nardin ([@UMMgl](https://github.com/UMMgl)) (© 2026, Apache-2.0). See [Credits and licensing](#credits-and-licensing). Unofficial: not affiliated with ARPAV.

**Contents:** [Examples](#example-dashboards) · [Rivers](#rivers) · [Weather](#weather) · [Automations](#automations) · [Actions](#actions) · [Help](#help) · [Installation in detail](#installation-in-detail) · [Quality and security](#quality-and-security) · [Credits and licensing](#credits-and-licensing)

## Example dashboards

Ready to paste, for the Bacchiglione river; the [examples gallery](examples/README.md) has the files, what each one needs and how to adapt it to your river. The river dashboards run JavaScript in your browser and need two third-party cards: read [Before you paste](examples/README.md#before-you-paste-code-and-third-party-cards) first.

<table>
<tr>
<td align="center" width="33%"><a href="examples/README.md#river-dashboard"><img src="https://raw.githubusercontent.com/UMMgl/ha-arpav-meteo-idro/main/docs/images/thumb_dashboard.png" alt="River dashboard with stations table and level charts"></a><br><b>River dashboard</b><br><sub>table, legend, charts with thresholds</sub></td>
<td align="center" width="33%"><a href="examples/README.md#map-of-the-stations"><img src="https://raw.githubusercontent.com/UMMgl/ha-arpav-meteo-idro/main/docs/images/thumb_map.png" alt="Map of the stations with their status"></a><br><b>Map of the stations</b><br><sub>built-in cards only</sub></td>
<td align="center" width="33%"><a href="examples/README.md#river-network-schematic"><img src="https://raw.githubusercontent.com/UMMgl/ha-arpav-meteo-idro/main/docs/images/thumb_network.png" alt="Schematic of the Bacchiglione river network" height="200"></a><br><b>River network schematic</b><br><sub>how the gauges are connected</sub></td>
</tr>
</table>

There is also a view with the [rain at a weather station](examples/README.md#rain-at-a-weather-station): totals over 1, 3 and 24 hours and today, rain per day and a notice when data are incomplete (built-in cards only).

## Rivers

Add the integration and choose **Hydrometric stations**: pick a river (the ones nearest to your home come first) and its stations. Each station becomes a device, read every 5 minutes from the ARPAV open data, and the stations are shown in river order, from upstream to downstream, for 89 stations on 23 ARPAV water bodies.

Each station is a device with these sensors:

| Sensor | Meaning |
|---|---|
| Water level | Last valid reading, in m, relative to the **local hydrometric zero** of the station: levels of different stations are not comparable and can be negative |
| Observed at | Time of that reading (ARPAV solar time, a fixed UTC+1, converted to UTC). Diagnostic, disabled by default on new installations |
| Status | `below_g1`, `g1_g2`, `g2_g3`, `above_g3` against the alert thresholds (GUARDIA1/2/3) published for the series; `no_thresholds` when ARPAV publishes none; `stale` when the reading is older than the staleness limit; `missing` when there is no valid reading |
| Trend | `rising`, `steady`, `falling`: least squares change over the last 4 valid readings, rising or falling from the threshold (default 5 cm) |
| Level change | That change, in m. Disabled by default on new installations (also available as `level_change_m` on the Status sensor) |
| Flow | Last valid discharge, in m³/s, from the `PORTATA` series of the station file. Created only for the stations that publish one, also after setup when a series appears (49 of the 115 in the 25 November 2026 registry, 12 of them only with `>>`); unavailable while the series holds no valid reading. Its `sensor_id` and `source_observed_at` are those of the discharge series |

Levels are relative to the **local hydrometric zero** of each station, so two stations cannot be compared, and a negative level is a real value. The levels and thresholds are automatic ARPAV data, not previously validated: this is not an official warning service, refer to ARPAV and Civil Protection.

You can change the river of an entry later (*⋮ → Reconfigure*) without deleting it: the entities of the previous river are replaced, and their old statistics stay in the database without an entity.

**More:** [station order and its sources, every attribute, the 24-hour samples, history completion, options and update timing](docs/rivers.md).

## Weather

Add the integration and choose **Weather location**: pick your municipality (it gives the ARPAV forecast zone) and a weather station, listed nearest to your home first. You get a `weather` entity with the station's current values and the twice-daily forecast of the zone, plus one sensor per value the station measures.

- **Sky condition, day and night.** ARPAV stations do not report it, so the integration computes it from the solar radiation by day and the night sky brightness by night, or takes it from a METAR or the forecast: you choose the source in the options.
- **METAR.** Optionally pick a nearby aerodrome (listed by distance) to get the cloud cover and to fill in what the station does not measure, typically visibility and pressure.
- **Change it later.** *Settings → Devices & services → ARPAV Meteo e Idro → ⋮ → Reconfigure* lets you pick another municipality, zone or station without deleting the location: the entities keep their entity IDs, so dashboards and automations keep working. A station can belong to one location only.
- **Where each value comes from.** Every entity says whether a value is measured by the station, by the aerodrome or comes from the forecast (`source` attributes).

**More:** [setup fields, options, how the condition is computed, METAR, data provenance, the sky brightness archive and the raw data](docs/weather.md).

## Automations

- **Threshold notifications** that wait until the river has stayed above an alert threshold for a while, ignore old or missing readings, and say when it is back below.
- **Moon phase** next to the river levels.
- **History import** for the days Home Assistant was offline.

The ready-to-use YAML and why it avoids false alarms are in [Automations and use cases](docs/automations.md).

## Actions

| Action | What it does | Fields |
|---|---|---|
| `arpav_meteo_idro.refresh_data` | Fetch the data now instead of waiting for the next update | `entry_id` (optional): one configuration entry; all when omitted |
| `arpav_meteo_idro.archive_brightness` | Import the night sky brightness of the last ~72 hours as statistics (weather locations) | `entry_id` (optional) |
| `arpav_meteo_idro.archive_hydro_history` | Fill missing hourly statistics of the water level sensors using complete source hours from the last 2–3 days. Returns `imported_hours` and, per level sensor, `hours`, `from`, `to` (enable "return response" in Developer tools to see it) | `entry_id` (optional) |

An `entry_id` that is not loaded, or that is of the wrong kind for the action, is
rejected with an error.

## Help

### Troubleshooting

* *Cannot connect while adding the integration*: the ARPAV servers are
  unreachable or returned an HTML page; try again later.
* *The data are delayed*: ARPAV publishes in batches, usually 20-60 minutes after
  the observation, and the integration reads the files every 5 minutes. The
  **Observed at** time (attribute `source_observed_at` on every sensor) is when
  the value was measured, not when it was downloaded.
* *A station is always `stale`*: check the station file
  (`source_url` attribute) for its latest `DATI` time; some stations stop
  publishing for maintenance. The staleness limit can be changed in the options.
* *A value is missing or a station is `missing`*: ARPAV writes sentinels such as
  `>>` where a measurement is not available. They are never turned into 0: the
  last valid value is kept and `quality` is `last_sample_invalid`; when the whole
  period holds only sentinels the status is `missing`.
* *A station has the status `no_thresholds`*: ARPAV publishes no alert
  thresholds (GUARDIA1/2/3) for it. The level is still reported; the thresholds
  are never borrowed from a nearby station.
* *The Observed at and Level change sensors are not there*: they are disabled by
  default on new installations (the same information is in the attributes and
  in the Trend sensor); enable them from **Settings → Devices & services →
  Entities**.
* *The icon in the HACS update dialog is a placeholder*: HACS 2.0.5 takes the
  icon from the central brands site, where this integration is not listed;
  Home Assistant 2026.11 and its Marketplace fix this. The integration page and
  the device pages show the local icon.
* *A Repairs issue says a station stopped publishing*: the newest valid water
  level kept for the station is older than 72 hours, or there is none at all
  (a defective file, with no level series or only unavailable values, is judged
  on the last valid sample kept: it raises nothing while that is recent). It is
  never raised while ARPAV is unreachable, and it disappears by itself when a
  recent value is published. If the station is out of service for good, use
  **Submit** in the repair to remove it from the entry (this is not possible for
  the only station of an entry: delete the entry instead); otherwise ignore it.
* *A Repairs issue says a station is no longer in the ARPAV registry*: the
  registry of hydrometric stations is read once a day and the selected station
  is missing from it although other stations of the river are listed. The
  station may have been renamed or decommissioned: remove it from the entry
  with the repair, or ignore the issue; it disappears when the station is listed
  again. A registry that cannot be read never raises it.
* *A Repairs issue says a weather station stopped publishing*: the station
  returned no observation, or its newest observation is more than 24 hours old.
  It is never raised for a network error. It cannot be fixed from the Repairs
  page: choose another station with **Reconfigure**, delete the entry, or ignore
  the issue, which disappears when the station publishes again.
* *A removed station still has a device*: devices of deselected stations are
  removed when the entry reloads; otherwise delete the device from its page.
* To report a problem, download the **diagnostics** of the entry (**Settings →
  Devices & services → ARPAV Meteo e Idro → ⋮ → Download diagnostics**): the
  coordinates, the municipality, the zone and the chosen weather, METAR and air
  quality stations are redacted; the river and its gauges are kept.
* Enable debug logging (see below) and look for `arpav_meteo_idro` in the logs.

### Known limitations

* ARPAV data are automatic and not previously validated; they may later change
  or be invalidated by ARPAV.
* Water levels are relative to the local hydrometric zero of each station: they
  are not altitudes and cannot be compared between stations.
* The verified display order covers the documented station paths in each profile.
  The graph describes connections at the scale of the named reaches and junctions.
  The display order gives no information about gate settings, travel times or backwater.
* Home Assistant cannot back-date states: the history of the days before the
  installation only reaches the long-term statistics, and only for the 2-3 days
  ARPAV still publishes.
* GUARDIA1/2/3 are the thresholds published by ARPAV for the series; they are
  not the official warning codes of the Civil Protection.

### Enable debug logging

If logs are needed for debugging or reporting an issue, use the following configuration.yaml:

```yaml
logger:
  default: error
  logs:
    custom_components.arpav_meteo_idro: debug
```

### Removing the integration

1. Go to **Settings → Devices & services → ARPAV Meteo e Idro**.
2. Open the menu (⋮) of each configuration entry (weather location or river)
   and choose **Delete**.
3. To uninstall the files, remove the repository in HACS (or delete
   `custom_components/arpav_meteo_idro`) and restart Home Assistant.

Statistics already imported stay in the database until they are deleted in
**Developer tools → Statistics**.

## Installation in detail

**With HACS** (custom repository):

1. In HACS, open **Custom repositories**, add `UMMgl/ha-arpav-meteo-idro` and choose **Integration**.
2. Open **ARPAV Meteo e Idro** in HACS, download the latest release and restart Home Assistant.
3. In Home Assistant, open **Settings → Devices & services → Add integration** and choose **ARPAV Meteo e Idro**.
4. Choose **Hydrometric stations** to add a river and its stations, or **Weather location** to configure weather.

**Manually:** Download `ha-arpav-meteo-idro.zip` from the [latest release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/latest). Extract its contents into `custom_components/arpav_meteo_idro/` under your Home Assistant configuration directory, restart Home Assistant and follow steps 3 and 4 above.

## Quality and security

- Home Assistant integration quality scale: **Silver** (next: Gold). Self-assessment and how to run the tests: [docs/quality_scale.md](docs/quality_scale.md).
- Security policy, how to report a vulnerability and how to verify a release (checksums, SBOM, build provenance): [SECURITY.md](SECURITY.md). Risk assessment, requirements and evidence: [docs/security/](docs/security).
- What changed in each release: [CHANGELOG.md](CHANGELOG.md); what comes next: [ROADMAP.md](ROADMAP.md).

## Credits and licensing

- Weather part and original code: Davide Cavestro, from [davidecavestro/arpa-veneto-weather](https://github.com/davidecavestro/arpa-veneto-weather).
- Hydrometric stations part (`hydro*.py`, related flow steps, tests and examples): Gianluca Nardin ([@UMMgl](https://github.com/UMMgl)).
- Flow (discharge) sensor of the hydrometric stations: Stefano Giraldo ([@giraz82](https://github.com/giraz82)), [#76](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/76) and [#103](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/103).

- Original code from [davidecavestro/arpa-veneto-weather](https://github.com/davidecavestro/arpa-veneto-weather): Copyright (c) 2024 Davide Cavestro, [BSD 3-Clause License](LICENSE-BSD-3-Clause).
- New files and modifications introduced in this fork: [Apache License 2.0](LICENSE).
- See [NOTICE](NOTICE) for details. ARPAV data are CC BY 4.0 (see Disclaimer).

## Disclaimer

This project is not affiliated with, endorsed by, or sponsored by ARPAV. ARPAV data are published under CC BY 4.0.

<details>
<summary>Terms of use and limitations of liability</summary>

This project is not affiliated with, endorsed by, or sponsored by ARPAV (Agenzia Regionale
per la Prevenzione e Protezione Ambientale del Veneto).

The data and information provided through this integration are sourced from the ARPAV API,
which is publicly available and licensed under the Creative Commons Attribution 4.0 Italy
(CC BY 4.0) license unless otherwise specified.

**Terms of Use**

All trademarks, logos, and distinctive signs visible on ARPAV's website are the property of
ARPAV and cannot be used without prior authorization.

Any reproduction, distribution, modification, or use of ARPAV's content must attribute the
source by citing "ARPAV" and providing the URL: http://www.arpa.veneto.it.

This project utilizes ARPAV's data strictly within the terms of the
[Creative Commons Attribution 4.0 Italy license](https://creativecommons.org/licenses/by/4.0/deed.it).

**Limitations of Liability**

ARPAV disclaims all responsibility for the accuracy, completeness, and timeliness of the data
provided via their API, and for any issues arising from its use. Users should refer to ARPAV's
official site for authoritative information.

For more details about ARPAV's copyright and licensing terms, visit their
[website](http://www.arpa.veneto.it/).

</details>

***

[commits-shield]: https://img.shields.io/github/commit-activity/y/UMMgl/ha-arpav-meteo-idro.svg?style=flat-square
[commits]: https://github.com/UMMgl/ha-arpav-meteo-idro/commits/main
[hacs]: https://www.hacs.xyz/docs/faq/custom_repositories/
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=flat-square
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen.svg?style=flat-square
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/UMMgl/ha-arpav-meteo-idro.svg?style=flat-square
[releases-shield]: https://img.shields.io/github/release/UMMgl/ha-arpav-meteo-idro.svg?style=flat-square
[releases]: https://github.com/UMMgl/ha-arpav-meteo-idro/releases
