<!-- SPDX-License-Identifier: Apache-2.0 -->
# Example dashboards

[← Back to the README](../README.md)

Ready-made views for the **Bacchiglione** river. Paste one into a dashboard and
your stations show up at once; for another river, regenerate them with the
[generator](#make-them-for-your-river). Click a picture to see it full size.

<table>
<tr>
<td width="50%" valign="top">
<a href="../docs/images/bacchiglione_dashboard.png"><img src="../docs/images/thumb_dashboard.png" alt="River dashboard: table of the stations with level, alert status, trend and time, a legend, a period selector and one level chart per station from upstream to downstream, with the G1-G3 alert thresholds"></a>

**[River dashboard](#river-dashboard)**<br>
Table of the stations, legend, alert badges, period selector (6 hours, day,
week, month) and one chart per station against its alert thresholds.<br>
<sub>Needs ApexCharts card, card-mod and one helper.</sub>
</td>
<td width="50%" valign="top">
<a href="../docs/images/bacchiglione_map.png"><img src="../docs/images/thumb_map.png" alt="Map of the hydrometric stations with their alert status as labels, and a table with level, status, observation time and quality"></a>

**[Map of the stations](#map-of-the-stations)**<br>
Every station on the built-in Map card with its status, and a table with
level, status, observation time and quality.<br>
<sub>Built-in cards only.</sub>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="hydro_network_bacchiglione.png"><img src="../docs/images/thumb_network.png" alt="Schematic of the Bacchiglione river network from Ponte Marchese to Pontelongo, with the Voltabarozzo diversion towards the Brenta and the Cagnola confluence at Bovolenta"></a>

**[River network schematic](#river-network-schematic)**<br>
How the gauges are connected, from the source to the sea, including the
diversion at Voltabarozzo and the Cagnola confluence.<br>
<sub>Built-in Picture and Markdown cards.</sub>
</td>
<td width="50%" valign="top">

**Files at a glance**

| View | English entity IDs | Italian entity IDs |
|---|---|---|
| River dashboard, full | [`…_full.yaml`](hydro_dashboard_bacchiglione_full.yaml) | [`…_full_it.yaml`](hydro_dashboard_bacchiglione_full_it.yaml) |
| River dashboard, basic | [`hydro_dashboard_bacchiglione.yaml`](hydro_dashboard_bacchiglione.yaml) | [`…_it.yaml`](hydro_dashboard_bacchiglione_it.yaml) |
| Map | [`hydro_map_bacchiglione.yaml`](hydro_map_bacchiglione.yaml) | [`…_it.yaml`](hydro_map_bacchiglione_it.yaml) |
| Schematic | [`hydro_network_bacchiglione.yaml`](hydro_network_bacchiglione.yaml) + [PNG](hydro_network_bacchiglione.png) | same |
| Rain at a weather station | [`rain_station.yaml`](rain_station.yaml) | [`rain_station_it.yaml`](rain_station_it.yaml) |
| Wind at Chioggia - Sant'Anna | [`wind_downstream_bacchiglione.yaml`](wind_downstream_bacchiglione.yaml) | [`…_it.yaml`](wind_downstream_bacchiglione_it.yaml) |
| Helper for the full dashboard | [`helpers_bacchiglione_en.yaml`](helpers_bacchiglione_en.yaml) | [`helpers_bacchiglione.yaml`](helpers_bacchiglione.yaml) |

Pick the file that matches the language of your entity IDs: Home Assistant
names them after its language at the time the stations were added
(`…_status` in English, `…_stato` in Italian).
The language of the texts of a view (headings, table, legend, period labels)
follows the same file, so the two cannot be mixed by choosing a file: if your
entity IDs are English but you want Italian texts (or the other way round), take
the file that matches your IDs and translate the texts in it, or regenerate the
view with the [generator](#make-them-for-your-river) and edit them.

</td>
</tr>
</table>

## How to add a view

1. **Install the cards it needs** (river dashboard only): in HACS search
   **ApexCharts card** and **card-mod**, download both, then reload the browser.
2. **Create the helper** (full river dashboard only): add the `input_select` of
   [`helpers_bacchiglione_en.yaml`](helpers_bacchiglione_en.yaml) for the
   English view or of [`helpers_bacchiglione.yaml`](helpers_bacchiglione.yaml)
   for the Italian one, or create the same helper from **Settings → Devices &
   services → Helpers**. The options, spelled exactly like this, are `Last 6
   hours`, `Last day`, `Last week` and `Last month` (helper
   `input_select.bacchiglione_chart_period`) in English, `Ultime 6 ore`,
   `Ultimo giorno`, `Ultima settimana` and `Ultimo mese` (helper
   `input_select.bacchiglione_periodo_grafici`) in Italian.

   > **Already have the English view with the Italian helper?** The English
   > view now uses its own helper, `input_select.bacchiglione_chart_period`:
   > create it from `helpers_bacchiglione_en.yaml` (the Italian helper is not
   > used by the English view any more and can be deleted).
   >
   > **Already have the helper from an earlier version?** The first option used
   > to be `Ultima ora` (last hour) and is now `Ultime 6 ore` (last 6 hours).
   > Edit the helper (**Settings → Devices & services → Helpers → Bacchiglione
   > periodo grafici → Settings → Options**) and rename that option, or the
   > 6-hour charts are never shown. Every sample of the last 6 hours (usually one every 10 minutes)
   > show the trend that a single hour did not.
3. **Paste the view**: open a dashboard, **Edit dashboard → ⋮ → Raw configuration
   editor**, and add the file as a new item under `views:` (or create a new
   dashboard and paste it as its only view).

### Before you paste: code and third-party cards

* **The river dashboards contain JavaScript.** Their charts use the
  `data_generator` option of the ApexCharts card: short functions that run in
  your browser, with the rights of your dashboard session, to read the
  `samples_24h` attribute. The files in this repository only read numbers from
  the integration's sensors and fetch nothing from the network. Review a
  dashboard YAML like code before pasting it, above all one that comes from
  somewhere else: any `data_generator` can run any script.
* **ApexCharts card and card-mod are third-party code** that runs with full
  access to your dashboards. They are not part of this integration and are not
  pinned or checked by it: install them from HACS, trust their authors, and keep
  them updated. card-mod is used for one layout rule only
  (`#graph-wrapper { min-width: 0; }`, see the details under *River dashboard*).
* The **map**, the **river network schematic**, the **rain view** and the **wind view** use
  built-in cards only and contain no JavaScript.

## River dashboard

The **basic** view has the table, 24-hour charts (every sample, usually 10 minutes apart) and
72-hour hourly means from the Recorder. The **full** view adds the legend,
alert badges and the period selector (6 hours, day, week, month).

The table lists the configured stations of the river (level, status dot, age of
the observation, trend arrow, read from the Status sensor attributes); the
charts show the monitored stations upstream to downstream, side by side on wide
screens and stacked on phones, with missing measurements left as gaps. The
24-hour charts draw every sample ARPAV publishes (usually 10 minutes apart) from the `samples_24h` attribute
through the ApexCharts `data_generator` (the other periods of the full views
use the Recorder). The 72-hour view shows hourly means from the Recorder,
including recovered hours. The last 6 hours and the last day are drawn from
`samples_24h`; headers show two decimals, like the table.

The charts use a **normalized scale**: the first alert threshold (G1) at 60%
and the third (G3) at 90% of the height, so every station is read against its
own thresholds. The Status sensor exposes this scale as `chart_min_m` and
`chart_max_m` (null when the thresholds are not published, unless you set an
axis ceiling, see [Options](../docs/rivers.md#options)). The area is blue
below G1 and yellow, orange, red above G1, G2, G3, filled from the bottom of
the axis (negative levels are real values).

Every chart shows its **vertical scale in metres**, with two decimals, so a
level can be read off the chart as well as from the header. If the scale takes
too much room in the narrow charts of the side-by-side row on wide screens,
regenerate the views with `--y-axis no-row` (scale only on phones and in the
72-hour charts) or `--y-axis off` (no scale), see
[Make them for your river](#make-them-for-your-river).

<details>
<summary>Two details of the views are deliberate (read before adapting the YAML)</summary>

* **Conditional charts are grouped.** The charts shown only for a period or a
  screen width sit inside a `vertical-stack` (phones, below 768 px) or a
  `horizontal-stack` (from 768 px), and the `visibility` conditions are on that
  container, never on an ApexCharts card. An ApexCharts card with its own
  `visibility` that is hidden when the view loads is created and detached before
  it finishes its first load, and it never draws when it is shown later (an
  endless spinner). If you adapt the YAML, keep the conditions on the container.
* **Charts follow the card width.** Every chart carries the card-mod rule
  `#graph-wrapper { min-width: 0; }`: without it `apexcharts-card` keeps the
  chart as wide as it was first drawn (300 px) inside a narrower card, and the
  newest data and the G1-G3 labels are clipped. The rule reaches into the card
  internals, so check it again after updating Home Assistant or
  `apexcharts-card`.

</details>

## Map of the stations

The Status sensor of each station already exposes the ARPAV `latitude` and
`longitude` attributes, so the built-in
[Map card](https://www.home-assistant.io/dashboards/map/) can show one marker
per station without any change to the integration. Paste the file as a new
view (it contains `title`, `path` and a sections layout like the other
examples), or copy only the `type: map` card into an existing view. Replace the
entity IDs if your stations or the entity language differ: use the Status
entity of each station (`..._status`, `..._stato` in Italian). The Map card
takes a fixed list of entities, so a new station must be added by hand.

Each marker shows the Status of the station (below G1, between thresholds,
stale, missing...); tapping it opens the entity dialog with level, observation
time (`source_observed_at`) and `quality` among the attributes. A table below the
map lists the same stations with level, a status dot (hollow for stale or missing
readings), observation time and quality, and skips any station whose coordinates
are not numeric. The map ignores entities without coordinates, so the other
sensors of such a station are unaffected. Marker colours cannot depend on the
state with the built-in card: use the table for the colour code.

## River network schematic

Copy [the PNG](hydro_network_bacchiglione.png) to
`www/arpav/hydro_network_bacchiglione.png` in your Home Assistant configuration
directory. Paste [the example card YAML](hydro_network_bacchiglione.yaml)
into a manual card on your dashboard. The card uses the built-in Picture and
Markdown cards. It shows the documented connections and gauge IDs, including the
two outlets at Voltabarozzo and the Cagnola confluence. The layout is schematic,
with no geographic scale or live flow indication.

To refresh the image after editing the topology, run
`python examples/generate_hydro_network.py` with Graphviz (`dot`) and the
DejaVu Sans font installed. Source references for the reaches are included in
[the profile](../custom_components/arpav_meteo_idro/hydro_topology.py).

## Rain at a weather station

A view with the rain measured at the rain gauge of an ARPAV **weather station**,
from the rainfall sensors of a *weather* entry of this integration (add **ARPAV
Meteo e Idro → Weather location**). It has an **entities** card with the totals
of the last hour, 3 hours, 24 hours and of today, a **statistics-graph** with the
rain of each of the last 7 days, and a **conditional** card that appears only
when the 24-hour total is `unknown` (a sample of its window is missing, or the
last one is too old) and shows how many samples were found and the rain found at
least (`samples_valid`, `samples_expected`, `coverage`, `partial_sum`).
It uses built-in cards only: [`rain_station.yaml`](rain_station.yaml) in English
and [`rain_station_it.yaml`](rain_station_it.yaml) in Italian, with the same
cards; take the one that matches the language of your entity IDs.

The entity IDs in the file are examples (station Legnaro, Padova): **replace them
with yours** (Settings → Devices & services → ARPAV Meteo e Idro → your weather
entry; the names are "Cumulative precipitation last 1 hour in …", "… last 3
hours …", "… last 24 hours …" and "Cumulative precipitation today in …").

* **It is the rain at one point**, the rain gauge of the station, not the rain
  over a basin or a municipality: the titles and the notes of the view say so.
* **The conditional card looks at the state `unknown`**, not at the `coverage`
  attribute: the built-in conditions compare states, and with the strict rule of
  the totals `coverage` below 1 is exactly the `unknown` state. It also appears
  when the last sample is more than 90 minutes old, or when a row is off the
  5-minute steps, and then `coverage` can be 1 (and `partial_sum` is absent).
* **The daily chart uses `change`** of the statistics of the today total (rain
  per day, as bars): that sensor is `total_increasing`, so it has no hourly
  `max`. The statistics start with the update that gave the sensors their
  current metadata (see the CHANGELOG, *Before you update*): older days can be
  empty. **The bars may underestimate**: the samples of the last 20 minutes or
  so of a day are published after midnight, when today's total is already the
  new day's (and `unknown` until its first sample), so that rain falls in no
  day. The rolling totals are `measurement`: chart their `max` or `mean`.
* The totals are described in [Rainfall totals](../docs/weather.md#rainfall-totals);
  for a notification with hysteresis see [Automations](../docs/automations.md).

## Wind at Chioggia - Sant'Anna

A small view with the wind of the ARPAV weather station **Chioggia -
Sant'Anna**: wind speed (a tile and a 24-hour history graph) and the direction
the wind comes from. It uses the wind sensors of a *weather* entry of this
integration, so it needs one more entry, besides the river: add **ARPAV Meteo e
Idro → Weather location (forecast and current conditions)** (in Italian,
"Località meteo"), pick the municipality of Chioggia, then the zone and the
station "Chioggia - Sant'Anna" (ARPAV station code `300000114`). It uses built-in cards only.

The entity IDs in the file are examples: **replace them with yours** (Settings →
Devices & services → ARPAV Meteo e Idro → the Chioggia entry; the names are
"Wind speed in …" and "Wind bearing in …").

**About the station.** The ARPAV station list gives 45.146 N, 12.276 E (45.14632,
12.27597) and an elevation of 0 m. Its straight-line distance from the
Bacchiglione gauges of the river dashboard, computed from the coordinates of
both ARPAV lists (rounded, so only indicative):

| Gauge | Distance |
|---|---:|
| Bovolenta | 30 km |
| Ponte San Nicolò | 36 km |
| Padova Voltabarozzo | 39 km |
| Montegalda | 58 km |
| Longare | 65 km |
| Vicenza | 72 km |
| Ponte Marchese | 75 km |

The example does **not** say where the station is relative to the river mouth:
it is a land weather station that measures wind at 10 m, not a lagoon or
sea-level measurement. Observed lagoon and sea data are tracked in
[#72](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/72). Data are
automatic and not previously validated.

## Make them for your river

The dashboard views are generated by
[`generate_hydro_dashboard.py`](generate_hydro_dashboard.py). For another
river, edit its `STATIONS` list (station ID, device name as ARPAV writes it, and
the G1-G3 thresholds ARPAV publishes or `None`, upstream first) and run
`python examples/generate_hydro_dashboard.py --lang it --full > view.yaml`:
`--lang en|it` picks the language of the entity IDs and of the texts of the
view (headings, table, legend, period labels) and `--full` the full view;
for a station without published thresholds, `--chart-max 334=10` sets the axis
ceiling (the same value as the integration option).
`--y-axis all|no-row|off` chooses where the vertical scale is shown: on every
chart (default), on every chart except the side-by-side row of wide screens, or
nowhere.

---

The levels and thresholds are automatic ARPAV data, not previously validated.
This is not an official warning service: refer to ARPAV and Civil Protection.
