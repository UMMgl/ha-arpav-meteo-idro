<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hydrometric stations (river water levels)

[← Back to the README](../README.md)

**Contents:** [Setup and station order](#setup-and-station-order) · [Sensors](#sensors) · [Attributes](#attributes) · [The 24-hour sample attribute](#the-24-hour-sample-attribute) · [Completing the level history](#completing-the-level-history) · [Reconfigure](#reconfigure) · [Options](#options) · [Data updates](#data-updates)

## Setup and station order

Besides weather locations, the integration can add the ARPAV
**hydrometric stations** of a river. Add the integration again and choose
**Hydrometric stations**, then the river and its stations. Automatic order
covers 89 stations across the 23 ARPAV water bodies with multiple gauges in
the 15 November 2026 registry. See the [profile coverage and sources](../docs/hydro_topology.md).
Other selected stations follow in their selected order. Rivers without a profile
use the selected order throughout.

In the setup the rivers nearest to the Home Assistant home location come first, each with the distance of its nearest station (for example "Bacchiglione – 3 km"), and the stations of the river show their distance too; nothing is preselected. Without a home location the rivers are listed alphabetically. The location is only used to sort the list: it is not logged or stored.

Since 0.16.0 the display order cannot be set by hand: the manual order field
of 0.15.x was removed and entries that had one are migrated to the verified
profile (see the changelog). Stations not covered by a profile follow the
profiled ones in the order they were selected.

The status sensor exposes `display_order_source`: `topology` for a station
covered by the documented profile, `selection` for any other station.
`topology_status: verified` means the same thing as `topology`.
The source URL, document reference, verification date and confidence are
available in the status attributes of covered stations. The [Bacchiglione
profile](../custom_components/arpav_meteo_idro/hydro_topology.py) represents the
Voltabarozzo diversion towards the Brenta and the Cagnola confluence at Bovolenta.
The two gauges at those junctions are placed at the named nodes for display.
The reach between Montegalda and Voltabarozzo summarizes the main connection
through Bassanello. The [SIR3 hydrological report (§2.2, figures 6–7)](https://www.comune.padova.it/urbanistica/Varianti_Pi_2021/44_progetto_variante_SIR3/051_NP00-00-D-Z2-RI-ID0001-001-A.pdf#page=8)
shows the additional urban Padova and Canale Battaglia branches, which are
outside this station-ordering profile.

Source: the ARPAV open-data XML files (`stazioni_idro.xml` and one
`<IDSTAZ>.xml` per station under `https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/`),
read every 5 minutes. ARPAV publishes in batches, usually 20-60 minutes after
the observation.

## Sensors

Each station is a device with these sensors:

| Sensor | Meaning |
|---|---|
| Water level | Last valid reading, in m, relative to the **local hydrometric zero** of the station: levels of different stations are not comparable and can be negative |
| Observed at | Time of that reading (ARPAV solar time, a fixed UTC+1, converted to UTC). Diagnostic, disabled by default on new installations |
| Status | `below_g1`, `g1_g2`, `g2_g3`, `above_g3` against the alert thresholds (GUARDIA1/2/3) published for the series; `no_thresholds` when ARPAV publishes none; `stale` when the reading is older than the staleness limit; `missing` when there is no valid reading |
| Trend | `rising`, `steady`, `falling`: least squares change over the last 4 valid readings, rising or falling from the threshold (default 5 cm) |
| Level change | That change, in m. Disabled by default on new installations (also available as `level_change_m` on the Status sensor) |
| Flow | Last valid discharge, in m³/s, from the `PORTATA` series of the station file. Created only for the stations that publish one, also after setup when a series appears (49 of the 115 in the 25 November 2026 registry, 12 of them only with `>>`); unavailable while the series holds no valid reading. Its `sensor_id` and `source_observed_at` are those of the discharge series |

## Attributes

The Status sensor also exposes `guardia1_m`/`guardia2_m`/`guardia3_m` (null when
not published, never 0), `quality`, `age_minutes`, `last_sample_valid`,
`display_order`, `display_order_source`, `topology_status`, `latitude` and
`longitude`. Covered stations include `topology_source_url`,
`topology_source_reference`, `topology_verified_on` and `topology_confidence`.
The Status sensor also shows `acquisition_status`, `last_successful_acquisition` and `next_retry_at` when
applicable. Every sensor exposes `station_id`,
`sensor_id`, `source_url` and `source_observed_at`.

## The 24-hour sample attribute

ARPAV station files hold one sample every 10 minutes (30 for some stations) for
the last 2-3 days, but a sensor state is a single value and the imported history
is hourly. To draw every sample, the **Water level** sensor exposes the last 24
hours as the attribute `samples_24h`:

```yaml
samples_24h:
  - ["2026-11-15T06:00:00+00:00", 1.43]
  - ["2026-11-15T06:10:00+00:00", 1.44]
  # ...
```

* A list of `[timestamp, value]` pairs, oldest first; timestamps are ISO 8601
  UTC, values in m rounded to the millimetre.
* The window ends at the newest valid sample, so a station that stopped
  publishing still shows what it last measured. Sentinels (`>>`) are left out
  (a gap, never a 0); negative levels are kept.
* Bounded: at most 288 points (about 12 kB), whatever the file holds; a 10-minute
  station gives 145 or fewer.
* **Not stored by the Recorder** (`_unrecorded_attributes`): it is live data for
  charts and does not grow the database. It is therefore only available for the
  last 24 hours; longer periods use the Recorder (hourly means).

Rules applied to the data: series are selected by `TYPE` and `ID`, never by
position; readings are sorted by time; sentinels such as `>>` are skipped and
never turned into 0; when the last sample is invalid the previous valid value is
kept and `quality` is `last_sample_invalid`; thresholds are never borrowed from a
nearby station.

## Completing the level history

Home Assistant cannot back-date states, but it can import statistics. Once a
day (03:20), at start-up and through the `arpav_meteo_idro.archive_hydro_history`
action, the hourly mean/min/max of the last 2-3 days that ARPAV still publishes
are written into the **statistics of the Water level sensor** of each station.
Missing hours are filled when ARPAV provides a complete set of observations.
Existing rows are preserved. Only hours ending at least an hour earlier are
eligible. Automatic recovery can be disabled in the options.

## Reconfigure

To move an entry to **another river** without deleting it, open *Settings → Devices & services → ARPAV Meteo e Idro*, use the **⋮** menu of the entry and choose **Reconfigure**: pick the river (the current one is preselected), then its stations (the ones in use stay selected when the river does not change).

- **The entities of the previous river are replaced.** The stations of the new river get their own devices and entities; the devices of the stations that are no longer selected are removed when the entry reloads, with their entities and their entity IDs. Dashboards and automations that used them must be updated. The long-term statistics already recorded for those entities (the statistic ID is the entity ID) stay in the database without an entity; you can remove them in *Developer tools → Statistics*.
- **What is kept:** the trend threshold, the staleness limit and the history completion setting. The axis ceilings of stations that are no longer selected are dropped; those of stations that stay selected are kept.
- The title becomes "*river* (ARPAV)". A river that another entry already uses is refused (*already configured*), and at least one station must be selected.
- Choosing the same river and other stations works like the options, except for one thing: a selected station that is no longer in the ARPAV registry is not offered in the list, so it is dropped (with its device) when you confirm. If the ARPAV registry cannot be read, the reconfiguration stops with *Unable to connect* and nothing changes.
- A weather location is reconfigured differently: [Reconfigure](weather.md#reconfigure).

## Options

Stations and their order, trend threshold (cm), staleness limit (0 = automatic:
90 minutes, longer for series published every 30 minutes), daily history
completion and the **axis ceiling for stations without thresholds**.

The axis ceiling is an optional text field, `station_id=metres`, several
separated by commas (for example `334=10, 595=8`): the stations must be selected
in the entry, each value between 0 (excluded) and 100 m, with a dot as decimal
separator. For a station that publishes no GUARDIA thresholds (such as
Voltabarozzo, 334) the Status sensor then exposes `chart_max_m` with that value,
`chart_min_m` null (the chart keeps a soft minimum from the data) and
`axis_ceiling_source: user`. Stations with ARPAV thresholds ignore the option:
the published values always win. The entry reloads when the options are saved.
The example dashboard generator takes the same value with `--chart-max 334=10`.

Station names: ARPAV writes accents as apostrophes (`Ponte San Nicolo'`); the
names shown (devices, `station_name` attribute) now carry the accent
(`Ponte San Nicolò`). Entity IDs and unique IDs do not change.

> The levels and thresholds are automatic ARPAV data, not previously validated.
> This is not an official warning service: refer to ARPAV and Civil Protection.

## Data updates

* Weather locations: every 5 minutes; METAR at most every 10 minutes; night sky
  brightness once a day.
* Hydrometric stations: every 5 minutes. ARPAV publishes in batches, usually
  20-60 minutes after the observation (the recorded files were generated about
  18 minutes after their last sample); polling more often than 5 minutes
  cannot show newer data and a longer interval would only add delay to the
  next batch, while each poll is one small file per station
  (at most 5 requests at once). The Water level sensor is written to the
  database only when a poll brings a new sample. The Status sensor is written at
  every poll, even when ARPAV has published nothing new, because its
  `age_minutes` and `last_successful_acquisition` attributes change each time:
  one state per poll, so 288 a day per station at the 5-minute interval (the
  other sensors of the station, Trend among them, are not written when nothing
  changed). To store fewer rows, exclude the Status sensors from the Recorder
  (`recorder:` → `exclude:` → `entities:`, listing their entity IDs) or shorten
  `purge_keep_days`. A station without a reading newer than
  the staleness limit is reported as `stale`. An unusable response retains the last valid reading and its timestamp, so
  it still becomes `stale` as it ages. Polling limits concurrent requests and
  backs off stations with repeated acquisition failures while continuing to
  poll healthy stations.

Dashboards, the map and the river schematic are in the [examples gallery](../examples/README.md).
