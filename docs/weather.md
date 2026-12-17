<!-- SPDX-License-Identifier: Apache-2.0 -->
# Weather locations

[← Back to the README](../README.md)

A weather location gives a Home Assistant `weather` entity with current conditions from an ARPAV station and the twice-daily forecast of its zone, plus one sensor per value the station measures.

**Contents:** [Setup](#setup) · [Reconfigure](#reconfigure) · [Preferences](#preferences) · [Current condition](#compute-the-current-weather-condition) · [METAR](#additional-observations) · [Data provenance](#data-provenance) · [Sky brightness archive](#archive-of-the-night-sky-brightness) · [Raw data](#expose-raw-data)

## Setup

This integration adds support for retrieving the Forecast data from the
[Arpav bulletin endpoint](https://api.arpa.veneto.it/REST/v1/bollettini_meteo_simboli_en)
and current conditions from
[Arpav meteogram endpoint](https://api.arpa.veneto.it/REST/v1/meteo_meteogrammi_tabella).

For this integration you must choose an Arpav forecast zone for forecast data and a weather station for current conditions. In the setup the weather stations are listed nearest to the Home Assistant home location first, each with its distance (for example "Legnaro (Padova) – 8 km"), and the province is shown once; nothing is preselected. Without a home location they are listed alphabetically. The location is only used to sort the list: it is not logged or stored.

For a **Weather location**, the setup wizard asks for:

  | Parameter | Required | Default Value | Description |
  | --------- | -------- | ------------- | ----------- |
  | `Comune ID` | Yes | None | Set the municipality to use for the *forecast zone lookup*, based on [synthetic forecast by zone](https://meteo.arpa.veneto.it/?page=comuni_geo). |
  | `Zone ID` | Yes | None | Set the *forecast zone*. |
  | `Station ID` | Yes | None | Choose the Weather Station for getting *current conditions* among the available ones. Check [the meteo variables page](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/meteo-idro-nivo/variabili_meteo). |

- Complete the wizard to save your data.
  If all goes well you should now have a new Weather entity with data from Arpav Forecast

> [!TIP]
You can configure multiple instances of the Integration, so properly name them to avoid confusion.

## Reconfigure

To move a location to another municipality, forecast zone or weather station without deleting it, open *Settings → Devices & services → ARPAV Meteo e Idro*, use the **⋮** menu of the location and choose **Reconfigure**. The three steps of the setup are shown again with the current values preselected; the options (sky condition sources, METAR aerodrome, air quality, thresholds) are left as they are.

- **Entities are kept.** Their `entity_id` values do not change (they keep the slug of the old station), so dashboards, automations and scripts keep working; the displayed names follow the new station. Only the internal unique IDs, which contain the station and the municipality, are renamed, and the location is reloaded once.
- **History mixes the two stations.** The history of an entity continues on the same entity, so it holds the readings of the old station and then those of the new one. The `station_id` attribute tells the readings apart in the entity history, but not in the long-term statistics, which have one series per entity.
- **Sky brightness archive.** Its statistics are kept per brightness station, not per entity: after a change of station a new series may start, and the old one stays in the database.
- **Check the METAR aerodrome.** The aerodromes in the options are listed by distance from the station: after changing the station the one you chose may no longer be the nearest.
- **One station, one location.** A station can belong to one location only: the setup and the reconfiguration refuse a station that another location already uses (`station_in_use`), and a combination of zone and station that already exists is refused as well. Locations created before this rule that already share a station are left as they are: such a location can still change its municipality or zone, but cannot move to a station that another location uses.
- **Hydrometric entries** are reconfigured differently: they change river (see [Reconfigure](rivers.md#reconfigure)).
- If ARPAV cannot be reached, the reconfiguration stops with *Unable to connect* and nothing changes.

## Preferences

Once you have configured a station, you can control some options from ⚙ (its _Configure_ action):

- **Expose JSON extra attribute for internal forecast data**: Expose additional attributes on the weather entity used internally for forecasts
- **Expose JSON extra attribute for raw original forecast data**: Expose additional attributes on the weather entity based on the data obtained from the remote api call
- **Expose extra attributes for raw original sensor data**: Expose as sensors the data obtaining from the remote api call
- **Compute the current condition**: Expose the weather state as computed from available metrics
- **Choose stations providing air-quality data**: Since the set of [stations differs](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/aria/qualita-aria-dati-in-diretta) between PM10, PM2.5 and Ozone, the user can choose a specific station for each of them. 
- **Current condition during the day**: Choose which source describes the sky while the sun is above the horizon
- **Current condition at night**: Choose which source describes the sky while the sun is below the horizon
- **Additional observations**: Optionally choose an aerodrome publishing METAR reports, to observe the sky and to complete the data the chosen station does not provide

## Compute the current weather condition

Since the stations don't provide data for current sky condition, the weather
state has been historically left to _Unknown_.
Since v0.5 this integration optionally computes the current sky condition
with a best-effort approach based on available sensors:
<dl>
<dt>
day - sun above the horizon
</dt>
<dd>
it compares the actual sunlight (Global Horizontal Irradiance) with the maximum expected
for the current sun position, as its elevation over the horizon and the azimuth actually reflects
the <i>latitude</i>, the <i>season</i> and the <i>time</i> of the day.<br>
Based on the nearest realtime data available for <a href="https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/meteo-idro-nivo/variabili_meteo">solar radiation</a>.
It also uses data such as <i>precipitation</i>, <i>wind speed</i> and <i>visibility</i> to make
the best possible estimate of the actual sky conditions.
</dd>
<dt>
night - sun below the horizon
</dt>
<dd>
it compares the actual night sky brightness with the maximum expected, based on the moon phase.<br>
Based on the realtime data available from the nearest station for the <a href="https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/luminosita-del-cielo/brillanza">night sky brightness</a>:
please note that this measure is not typically supplied directly by the chosen station, so we have to fallback to the nearest station providing this data.
</dd>
</dl>

> [!NOTE]
The current weather condition computation is enabled by default since v0.12.<br>
In order to disable it, go to <i>Settings > Devices & services > ARPAV Meteo e Idro</i>.<br>
Click on the gear on the station you are interested in.<br>
Then choose <i>Compute the current condition: &gt; <b>Don't compute</b></i>.

> [!TIP]
Choose  <i>Compute the current condition</i>: <i>From sensors
using custom thresholds</b></i> to set custom thresholds
for separately switching between <i>clear</i>, <i>partly cloudy</i> and <i>cloudy</i>
during day and night.

### The current condition during the day

Solar radiation is measured by the station itself, so where it is available the
daytime sky is inferred from a local, near real-time measurement, and that stays
the default. It is not available everywhere though: **92 of the 223 stations of
the MGRAMMI network carry no pyranometer**, and for those the daytime condition
would be `unknown` all day long, every day. The sun very low over the horizon is
the same problem for a shorter while, since the ratio between the measured and
the expected irradiance means little around sunrise and sunset.

The choice is therefore left to the user, under _Current condition during the
day_:

| Option | Behaviour |
| ------ | --------- |
| _Solar radiation only_ | The default, and the historical behaviour: use the irradiance ratio, and leave the condition unknown when the station measures no radiation |
| _Solar radiation, METAR observation as a fallback_ | Use the irradiance ratio when available, otherwise the cloud cover observed by the configured aerodrome. Both are observations, so no forecast is ever served |
| _METAR observation, forecast as a fallback_ | Always use the aerodrome, and the bulletin when no report is available: for a station whose nearest aerodrome is closer, or more representative, than its own pyranometer |
| _Forecast bulletin_ | Always use the bulletin |
| _Leave it unknown_ | Report no condition unless the station measurements alone decide it (rain, fog, wind) |

### The current condition at night

The night is the harder part, because no single source works everywhere:

- the **night sky brightness** network publishes its readings in a single daily
  batch (around 09:30, standard time), so at night the latest reading normally
  describes the *previous* night rather than the current one, and is discarded
  as stale;
- the **forecast bulletin** is always available and covers the whole region, but
  it is a forecast, not an observation;
- a **METAR** report is an actual observation of the sky, published every 30
  minutes, but it comes from the nearest aerodrome, which may be tens of
  kilometres away;
- some setups are better off with **no value at all** than with a value that is
  not measured.

The choice is therefore left to the user, under _Current condition at night_:

| Option | Behaviour |
| ------ | --------- |
| _Sky brightness, forecast as a fallback_ | The default, and the historical behaviour: use the brightness reading when it is fresh enough, otherwise the bulletin |
| _Sky brightness only_ | Use the brightness reading when fresh, otherwise leave the condition unknown |
| _METAR observation, forecast as a fallback_ | Use the cloud cover observed by the configured aerodrome, and the bulletin when no report is available |
| _Forecast bulletin_ | Always use the bulletin |
| _Leave it unknown_ | Report no condition unless the station measurements alone decide it (rain, fog, wind) |

Whatever the choice, the weather entity says which one was used through its
`condition_source` attributes: see [Data provenance](#data-provenance).

## Additional observations

ARPAV stations do not observe the state of the sky, and several of them report
neither visibility nor pressure: those sensors stay `unknown`. Aerodromes do
observe all of it, and publish a
[METAR](https://en.wikipedia.org/wiki/METAR) report every 30 minutes, with cloud
cover reported layer by layer.

Under _Additional observations_ you can select one, from the list of aerodromes
around the station, **sorted by distance**. When configured, it provides:

- the **cloud coverage** of the weather entity, as a percentage of the sky;
- the **current condition**, day or night, if you selected one of the METAR
  options above;
- any value **missing** from the chosen ARPAV station, typically visibility and
  pressure, unless you turn that off.

Values taken from a METAR are marked with `source: metar`, so they can always
be told apart from the ones measured by the ARPAV station.

> [!IMPORTANT]
Distance matters more than it seems: an aerodrome 60 km away describes the
general state of the sky well, and local fog or low stratus poorly, which in the
Po valley is exactly the typical winter situation. The distance of each
aerodrome is shown in the selection list.

> [!TIP]
Not every aerodrome reports around the clock: the smaller ones only publish
during their opening hours, and the list says which ones are reporting at the
moment. Choosing one is perfectly fine — reports older than 90 minutes are
ignored, so outside those hours the values simply go back to being missing and
the night condition falls back to whatever you configured. A nearby aerodrome
reporting only by day can still be a better choice than a distant one reporting
always.

> [!NOTE]
Reports are retrieved from the
[Aviation Weather Center](https://aviationweather.gov/data/api/) of the US
National Weather Service, which requires no credentials, and are fetched at most
once every 10 minutes, since a METAR is issued every 30.

## Data provenance

A single weather station in Home Assistant is fed by several distinct ARPAV
networks: the [meteogram](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/meteo-idro-nivo/variabili_meteo)
network for the observations, the [air quality](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/aria/qualita-aria-dati-in-diretta)
network, the [night sky brightness](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/luminosita-del-cielo/brillanza)
network and the forecast bulletin. They have different locations, different
sampling intervals and different publishing latencies, and not every value is
an observation: some are forecasts.

Every entity therefore reports where its value comes from, as extra state
attributes:

| Attribute | Description |
| --------- | ----------- |
| `source` | Origin of the value: `station`, `air_quality_station`, `sky_brightness_station`, `metar`, `forecast` or `unknown` |
| `source_name` | The reporting station, or the forecast zone |
| `source_observed_at` | When the value was observed at the origin, which can be well before the last update |
| `value_kind` | What the value is: `measured` (as observed, e.g. the rain of the last 5 minutes, the temperature, the air quality or a METAR value), `derived` (computed from measured values: the rainfall intensity and totals) or `forecast` (from the bulletin, e.g. the precipitation probability) |

`source` keeps its meaning: the rainfall totals are still `source: station`,
since they come from the station alone, and `value_kind: derived` says they are
computed. The current condition has no `value_kind`: its rule says how it was
decided (see below).

The weather entity exposes the same information for the current condition,
prefixed with `condition_`, plus `condition_source_rule`: the criterion that
decided the condition, one of `precipitation`, `visibility`, `wind`,
`solar_radiation`, `sky_brightness`, `cloud_cover` or `forecast`.

> [!TIP]
`condition_source` is the honest way to tell a measured condition from a
forecast one: for example a `cloudy` state coming from
`source: station, source_rule: solar_radiation` is measured sunlight, while
`source: forecast` means the sky could not be measured and the bulletin was
used instead.

### Rainfall totals

The rainfall sensors over 1, 3, 6, 12 and 24 hours, today and (disabled by
default) 48 hours are computed from the station's rain gauge, which ARPAV
publishes every 5 minutes, usually 15-25 minutes late. Each sample is the rain
of the 5 minutes that end at its time. The totals over hours are rolling sums
(`state_class: measurement`: they go down when rain leaves the window); today's
total grows until midnight and starts again (`total_increasing`); the rain of
the last 5 minutes is in mm and the intensity in mm/h. Since 0.17.0 their state
classes and the unit of the 5-minute rain changed, which affects the long-term
statistics: see *Before you update* in the [changelog](../CHANGELOG.md).

**A point measurement, not the basin.** The value is the rain at the rain gauge
of one station. It says nothing about the rain over a river basin or a
municipality, which can be very different a few kilometres away: do not read it
as "rain on the basin". The entities and the messages of the examples speak of
"rain at the station".

- **A window ends at the last published sample**, not at the clock: the 1 hour
  total is always one full hour, the hour up to that sample. It is the interval
  `(window_start, window_end]`: the sample stamped `window_start` belongs to the
  5 minutes before and is left out.
- **Today** starts at midnight, Italian time (Europe/Rome), so on the days the
  clock changes it lasts 23 or 25 hours. Just after midnight, until the first
  sample of the new day is published, it is `unknown`.
- **A missing sample is never counted as 0 mm.** A total is a number only when
  every sample of its window is there. Otherwise the sensor is `unknown` and
  `partial_sum` gives the sum of the samples found: a lower bound, since the
  missing ones may have held rain. A sample that is not a number zero or more
  (for example `>>`) or that is above 500 mm in 5 minutes counts as missing.
  A sample that is not on the 5-minute steps counted back from the last one
  (another interval, or a single row out of line) makes the total `unknown`
  too, since its rain could not be counted; a series shifted as a whole (all
  samples at :02, :07, ...) is still counted normally. So a single lost sample
  makes the 24 hour total `unknown` for up to 24 hours, and today's total until
  midnight.
- A row dated more than 10 minutes after the Home Assistant clock is ignored:
  it cannot be a published sample yet.
- **The 48 hour total is disabled by default** (enable
  `precipitation_cumulative_48h` in *Settings → Devices & services → Entities*)
  and follows the same rules. It needs 48 hours of samples, and the ARPAV
  series was long enough when measured: it starts at 00:05 solar time
  (UTC+01:00) of the day before yesterday. In the readings of the night
  13→14/12/2026 the start moved to the next day between 00:55 and 01:00 solar
  time, that is at 00:00 UTC, and right after it the history was **48.67
  hours** (about 40 minutes of margin over 48 h). That is **one night**: in
  the only other night measured (06→07/12) the readings stopped at 00:45, before the move, and
  a reading on 28/11 at 01:05 already showed the new start. That the move
  happens at 00:00 UTC every night (so at 02:00 Italian time in summer) is an
  extrapolation, not measured. So the window is expected to be complete, not
  guaranteed: nothing ARPAV promises. If it shortens its history, or moves the
  start earlier, the sensor becomes `unknown` and says so with `coverage`. There is no 72 hour total: a single download is never long enough.
- **Old data is not "the last hours".** When the last sample is more than 90
  minutes old, every total is `unknown`.
- A METAR report never fills a rainfall sensor.

Each total has these attributes:

| Attribute | Description |
| --------- | ----------- |
| `window_start`, `window_end` | Limits of the window, `(start, end]`; `window_end` is the last sample, the same as `source_observed_at` |
| `samples_expected`, `samples_valid` | Samples the window needs (12 per hour, 576 for 48 hours) and valid samples found |
| `coverage` | `samples_valid / samples_expected`, from 0 to 1: the total is a number only at 1 |
| `age_minutes` | Minutes between `window_end` and the last update |
| `partial_sum` | Only when `coverage` is below 1: the sum of the valid samples, a lower bound |

`last_update`, `window_start`, `window_end` and `age_minutes` change at every
update: they are in the state but the Recorder does not store them, for every
weather sensor. `source_observed_at`, `coverage`, the sample counts and
`value_kind` are stored.

The rainfall intensity (`precipitation_hourly`, mm/h) is the rain of the last
sample scaled to one hour; it is `unknown` when that sample is missing.

## Archive of the night sky brightness

The [night sky brightness](https://www.arpa.veneto.it/dati-ambientali/dati-in-diretta/luminosita-del-cielo/brillanza)
network publishes its readings in a single batch a day, around 09:30 standard
time, so a night value only becomes available the morning after. That makes it
unusable to describe the current sky, but it remains a genuine measurement of
the night that has just passed.

Enabling _Archive the night sky brightness as long-term statistics_ imports
those readings with their real timestamps, for the three brightness stations
nearest to the chosen weather station:

- statistics are hourly, with mean, minimum and maximum, in `mag/arcsec²`;
- they are named `arpav_meteo_idro:sky_brightness_<station>` and can be
  charted with a `statistics-graph` card;
- the API exposes about the last 72 hours and they are all re-imported at every
  run, so a day spent offline recovers by itself, with no duplicates;
- the import runs at 11:15 local time, after the daily batch, and once at
  startup. The `arpav_meteo_idro.archive_brightness` service runs it on
  demand.

> [!NOTE]
This is entirely separate from the real-time path: no entity and no automation
is fed by these statistics. They serve to recalibrate the night thresholds on
the values a given area actually reaches, and to check after the fact what the
forecast fallback got right. Requires the `recorder` integration, which is
enabled by default.

## Expose raw data

In order to get the raw data for advanced stuff in HA, from the UI go to
_Settings > Devices & services > ARPAV Meteo e Idro_.
<br>
Press the _CONFIGURE_ button on the integration entry.
<br>
Enable the option you need among:

<dl>
<dt>
Expose JSON extra attribute for internal forecast data
</dt>
<dd>
JSON representation of the internal data structure serving forecasts
</dd>
<dt>
Expose JSON extra attribute for raw original forecast data
</dt>
<dd>
JSON representation of the raw forecast data, as obtained from the bulletin remote endpoint
</dd>
<dt>
Expose extra attributes for raw original sensor data
</dt>
<dd>
Raw data from the meteogram remote endpoint, exposed both as single attributes (prefixed with <i>raw_</i> leading to related value) plus the list of raw objects representing last available sensor observation, along with description, unit of measure, date/time.
</dd>
</dl>
