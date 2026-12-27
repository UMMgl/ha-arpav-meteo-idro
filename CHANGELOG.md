## [Unreleased]
### :lock: Security
- **hydro**: a hydrometric sample dated in the future (for example `ISTANTE="999912312300"`, from a clock or formatting error at ARPAV) is no longer accepted, for the level and for the discharge. It was read as `valid` with a negative age and, being newer than every later correct file, made those be discarded as `older_observation` until a restart, so the station stayed frozen (an alert threshold could be missed). A sample is now ignored when it is more than 10 minutes ahead of the Home Assistant clock and later than the run instant of its own file (`ISTANTERUN`) plus 10 minutes, or when it is more than 2 hours ahead of the clock. The run instant never drops a sample that is not ahead of the clock, so a stale header, or one in another time convention, cannot hide recent data (a run instant more than 2 hours from the clock is ignored). The clock bound does not depend on the ARPAV time convention, so data stamped in summer local time, if ARPAV ever did that (not seen: all the fixtures are from November), are not dropped. A warning is logged once per station and series (level, discharge) whenever any sample is ignored this way (including a year 9999 one or one without a run instant), and again after a clean file. Data from the past are unchanged. Found by a blind review (RC-02)
- **supply chain, tests**: grpcio 1.85.1, which Home Assistant's cloud client (`hass-nabucasa`) brings into the test and CI lock, has CVE-2026-149818 (GHSA-7cp4-9h55-9589), a use after free in the AsyncIO gRPC server; the test lock now uses the fixed 1.85.5 through `requirements_test.overrides`. The integration does not install or import grpcio and the tests run no gRPC server; reported by Aikido
- **supply chain, tests**: CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, medium) of Pillow 13.0.0, which has no fixed version and is required by Home Assistant, is accepted until 2027-03-12 for the test lock and `requirements_ha.txt` only. The integration does not install Pillow, and neither it nor its tests import it; see "Accepted findings" in `SECURITY.md`
- **supply chain, release**: the SBOM step of the release workflow no longer installs the manifest requirement (`defusedxml>=0.7.1`, no exact version, no hashes) into the venv whose interpreter `cyclonedx_py environment` starts, in the job that holds `contents: write` and `id-token: write`, before the checksums and the attestation. It installs the new hash-pinned `requirements_runtime.txt` (`--require-hashes --no-deps --only-binary`), whose version and hashes equal those of `requirements_release.txt`, and starts the interpreter with `-E`; `tests/test_requirements_runtime.py` keeps the lock equal to the manifest. Found by a blind review (RC-01). Checked: on a local run (Windows, not the runner) the lock installs with `--require-hashes` and `cyclonedx_py environment -E` lists `defusedxml` in the SBOM. Not checked: the step on a runner; it runs only for a tag (a Release run on a branch stops at the gate dry-run), so its first run is the next tag
- **diagnostics**: the diagnostics of a weather entry no longer show the forecast zone, the METAR aerodrome and the air quality stations, which tell roughly where the user lives; the station and zone codes are also removed from the text of the last error, including the night sky brightness station nearest to the user. Diagnostics downloaded with an earlier version and attached to a public issue still contain them. The river and the gauges of a hydrometric entry are kept, since a report needs them. Found by Aikido and by a blind review (RC-07)

### :boom: Breaking Changes
- **weather, rainfall**: the rainfall totals over 1, 3, 6, 12 and 24 hours and today no longer count a missing sample as 0 mm. A total is a number only when every 5-minute sample of its window is there; otherwise the sensor is `unknown` and the new attribute `partial_sum` gives the sum of the samples found, as a lower bound. A sentinel such as `>>`, text, NaN, a negative value or more than 500 mm in 5 minutes counts as missing. A sample off the 5-minute steps counted back from the last one (another interval, or a single row out of line) makes the windows that hold it `unknown` too, since its rain could not be counted; a series shifted as a whole (all samples at :02, :07, ...) stays valid. A row dated more than 10 minutes after the Home Assistant clock is ignored. The windows end at the last published sample, not at the clock, so the 1 hour total is always a full hour, and they are the interval `(start, end]`, so the sample at the start, which belongs to the 5 minutes before, is no longer added. Totals are also `unknown` when the last sample is more than 90 minutes old, and today's total just after midnight until the first sample of the day is published. The values can therefore differ slightly from 0.16.5. **Before you update:** an automation or template that compares a rainfall total with a number (for example a `numeric_state` trigger) does not fire while the total is `unknown`; check that this is what you want, or read `partial_sum` and `coverage`. See [Rainfall totals](docs/weather.md#rainfall-totals) (#47)
- **weather, rainfall, long-term statistics**: the state class and the unit of the rainfall sensors change, so Home Assistant sees different metadata for the same statistics. The totals over 1, 3, 6, 12 and 24 hours and the intensity (`precipitation_hourly`, `mm/h`) are now `state_class: measurement` (they were `total_increasing`, wrong for a sum that falls when the rain leaves the window: Recorder read every fall as a reset and added the sum again, so their `sum` statistics were inflated); `measurement` is the only class Home Assistant allows for `precipitation_intensity`. The rain of the last 5 minutes (`precipitation`) now has the unit `mm` instead of `mm/5min`, which is not a unit Home Assistant accepts for `precipitation`. The entity IDs and unique IDs are kept; "today" stays `total_increasing`, reset at midnight Europe/Rome. **Before you update:** checked by a test that compiles the statistics with the Recorder of Home Assistant 2026.12.0, first with the old unit and state class and then with the new ones: (a) `mm/5min` → `mm` cannot be converted, so Home Assistant **stops compiling the long-term statistics of the 5-minute rain sensor** and raises a *units changed* issue in *Developer tools → Statistics* until you act there: use the fix it offers (update the unit of the stored statistics, or delete the old ones); until then that sensor has no new statistics. (b) The change of state class of the totals and of the intensity has no issue of its own in that code (the issues are `state_class_removed`, `units_changed` and `mean_type_changed`) and the old rows are not removed: the old `sum` series of the rolling totals stay in the database, inflated, and can be deleted in *Developer tools → Statistics*; the new statistics are the hourly mean, minimum and maximum. The history of the states is not affected. A card that charts the `sum` of one of these sensors shows nothing new from the update on: chart the mean or maximum. Checked: the allowed combinations of device class, state class and unit in `sensor/const.py` of 2026.10.4 and the statistics rules in `sensor/recorder.py` (read from the release wheel); the test also applies the new unit to the stored statistics: the old values are kept and the compilation goes on. After the update Home Assistant no longer returns the old `sum` values of the totals. Not checked: the text of the Statistics dialog, and an update of a real installation with a long history (#47)

### :rocket: Features and enhancements
- **weather**: a weather location can be reconfigured (*Settings → Devices & services → ⋮ → Reconfigure*): change the municipality, zone or station without deleting it. The three steps of the setup are shown again with the current values preselected, and the options are kept. The entities keep their `entity_id` values: before the reload their unique IDs in the entity registry are renamed to the new station and municipality, so dashboards and automations keep working; the history of each entity continues and mixes the readings of the old and the new station (the `station_id` attribute tells them apart). Check the METAR aerodrome in the options after changing the station. If the new zone and station already belong to another entry the reconfiguration stops with *already configured*. Hydrometric entries are reconfigured differently (change of river, below) (#123, part of the Gold rule `reconfiguration-flow` of #6)
- **hydro**: a hydrometric entry can be reconfigured (*⋮ → Reconfigure*): choose **another river** and its stations without deleting the entry (the river is the identity of the entry, so this is how you change it). The title and the unique ID of the entry follow the new river; the trend threshold, the staleness limit and the history completion setting are kept, and the axis ceilings of stations that stay selected too. **The entities of the previous river are replaced**: the devices of the stations no longer selected are removed on the reload, so dashboards and automations that used them need updating; their long-term statistics stay in the database without an entity. A river that another entry already uses is refused. With this the Gold rule `reconfiguration-flow` is met (#124, #6)
- **weather**: **a weather station can belong to one entry only**: the setup and the reconfiguration refuse a station already used by another entry (`station_in_use`). Until now the same station in two zones was accepted, but the two entries shared the same sensor unique IDs and the second one lost its sensors. Existing entries in that situation are left as they are (#123)
- **hydro, repairs**: a Repairs issue (warning) tells you when a selected hydrometric station stops publishing (the newest valid level kept is older than 72 hours, or there is none; a defective file is judged on the last valid sample kept; never while ARPAV is unreachable) or is no longer in the ARPAV registry (read once a day with its own timer, whatever the history archive option, and believed only when it still lists stations of the river). Both can be fixed from the Repairs page by removing the station from the entry (not the only one of an entry: the repair explains to delete or reconfigure it); the issues are deleted when the data come back, when the station is deselected and when the entry is removed. First part of the `repair-issues` Gold rule (#125, #6)
- **weather, repairs**: a Repairs issue (warning, not fixable) tells you when the station of a weather entry returns no observation (the `no_station_data` failure, so a network error never raises it, also while the entry is still retrying its first setup) or its newest observation is more than 24 hours old; it points to Reconfigure, and is deleted when the station publishes again and when the entry is removed. With this the `repair-issues` Gold rule is done (#126, #6)
- **weather, provenance**: every weather sensor that reports a `source` has the new attribute `value_kind`: `measured` (an observation of the station, of the air quality network or of the aerodrome), `derived` (the rainfall intensity and totals, computed from the station's samples) or `forecast` (the precipitation probability of the bulletin). `source` keeps its meaning: the rainfall totals are still `source: station`. Each rainfall total also has `window_start`, `window_end`, `samples_expected`, `samples_valid`, `coverage` and `age_minutes`. (#47)
- **weather, rainfall**: new sensor **Cumulative precipitation last 48 hours** (`precipitation_cumulative_48h`), **disabled by default** (enable it in *Settings → Devices & services → Entities*): the rain of the last 48 hours at the station, for the slow response of rivers. Same rules as the other totals: `state_class: measurement`, a number only when every 5-minute sample of the window is there (otherwise `unknown`, with `coverage` and `partial_sum`), `value_kind: derived`, interval `(start, end]` anchored to the last sample. In the one night measured right through the move of the series start (13→14/12/2026, between 00:55 and 01:00 solar time, 00:00 UTC) the ARPAV series was at least 48.67 hours long; the readings of 06→07/12 stopped at 00:45, before the move, and one of 28/11 at 01:05 already showed the new start. That the move happens at 00:00 UTC every night is an extrapolation, so the window is expected to be complete but this is not guaranteed; if ARPAV changes the depth of its history the sensor becomes `unknown` and says so with `coverage`. A 72 hour window is not offered: a single fetch is never long enough (#47)
- **examples, docs**: new view `examples/rain_station.yaml` (English) and `rain_station_it.yaml` (Italian), built-in cards only: the totals of the last hour, 3 hours, 24 hours and today, the rain per day (statistics-graph of the `change` of today's total) and a card that appears when the 24-hour total is `unknown`, with the samples found and `partial_sum` (the daily bars may underestimate: the samples of the last 20 minutes of a day arrive after midnight). [Rainfall totals](docs/weather.md#rainfall-totals) now says that the value is a point measurement and not the basin, and why the 48 hour total (disabled by default) is expected to be complete, though ARPAV does not guarantee it. [Automations](docs/automations.md) has a rainfall notification with hysteresis in two styles: `input_boolean` helper with `mode: queued`, `for:` on the reset and a re-check at start and reload, and a template binary sensor with `delay_on` / `delay_off`; `unknown` never closes an episode. The automations and the template sensor are run by tests in Home Assistant 2026.12.0, as written in the page, with a simulated clock and notification; the views are checked for structure only (#47)

### :bug: Bug Fixes
- **hydro**: an `ISTANTE` such as `000101010000`, a valid date with no UTC equivalent, raised an uncaught `OverflowError` that made every station of the river unavailable; it is now a malformed instant, so only that sample is skipped (and a header instant is read as absent). Found by a blind review (RC-03)
- **weather, rainfall**: a PREC value that is not a number (for example `>>`) no longer makes the whole weather update fail, which made temperature, wind and every other sensor unavailable; the rainfall is computed in a separate module, `rain.py`, that never raises on the content of the data, and anything that still goes wrong there leaves the other observations available. The rain of the last 5 minutes and the intensity are `unknown` when the last sample is not valid, instead of failing. A METAR report never fills a rainfall sensor (#47)

### :gem: Quality
- **quality scale**: the release tier required for a stable tag is raised to **Gold** (`release_tier = "gold"` in `pyproject.toml`): the reconfiguration flows and the Repairs issues complete the Gold rules, which are now all done or exempt; the per-module coverage required by the gate is checked by the Release workflow (#127, #6)
- **recorder**: the weather sensors no longer store `last_update`, `window_start`, `window_end` and `age_minutes` in the database (`_unrecorded_attributes`): they change at every update, so each update wrote a new attributes row for every sensor. They are still in the state; `source_observed_at` is still stored (#47)
- **tests**: `tests/test_rain.py` covers the rainfall windows without Home Assistant, with a property test (Hypothesis) on arbitrary rows; the weather tests use a complete 5-minute rain series instead of three scattered samples; `rain.py` is type-checked by mypy in strict mode (#47)

### :wrench: Chores
- **ci**: the version comments of `requarks/changelog-action` (`v1.11.0`) and `gitleaks/gitleaks-action` (`v2.3.9`) name the full version instead of the moving major tag; the pinned commits are unchanged. Upstream moved `v1` to 1.12.0 on 2026-12-16 and zizmor, which compares the comment with the tag, failed on every pull request
- **release**: record 0.16.5 (Silver) in `[tool.arpav_meteo_idro.released]` and its release evidence in the evidence register; roadmap updated with 0.16.5 released and the follow-ups of its UX check and of the pip-audit accepted findings

## [0.16.5] - 2026-12-13
### :boom: Breaking Changes
- **hacs**: the minimum Home Assistant version is **2026.8.0** (it was 2026.6.0). **Before you update:** check your Home Assistant version in **Settings → About**; on 2026.6 or 2026.7 HACS does not offer this update and you stay on 0.16.4 until you upgrade Home Assistant. Why: the device of a deselected station is now removed with `async_remove_device` (#147); from 2026.8.0 a device belongs to a single config entry, so this is exactly what the old call did. On 2026.6 and 2026.7 a device could still belong to several entries, and the new call would delete it, with the entities of the other entry, instead of only detaching it (checked on 2026.7.4 and 2026.8.0)

### :lock: Security
- **supply chain**: four advisories of orjson 3.13.0 (PYSEC-2026-4403, PYSEC-2026-4404, PYSEC-2026-4405, PYSEC-2026-4406), which has no fixed version and is required by Home Assistant 2026.12.0, are accepted until 2027-03-12 for the test lock (`requirements_test.txt`) and `requirements_ha.txt` only; orjson is not shipped with the integration. The accepted findings are listed in `.github/pip-audit-accepted.txt`: the pip-audit step of the Security workflow accepts an ID only for the requirements file named in its entry, never for the `manifest.json` requirements, and fails when an entry has expired, is malformed or no longer matches a finding, so an upgrade removes the exception. `SECURITY.md` ("Accepted findings") gives the reasons and the compensating controls; a test checks the file in every test run

### :rocket: Features and enhancements
- **examples**: the period selector of the full example dashboards offers **Last 6 hours** (`Ultime 6 ore`) instead of the last hour, drawn from every sample ARPAV publishes (usually 10 minutes apart; some stations, such as Padova Voltabarozzo, every 30) in `samples_24h`, so a short period shows a trend and not a single flat hour. **Before you update:** if you already created the helper `input_select.bacchiglione_periodo_grafici`, rename its first option from `Ultima ora` to `Ultime 6 ore`; the exact list is now `Ultime 6 ore`, `Ultimo giorno`, `Ultima settimana`, `Ultimo mese` (see `examples/helpers_bacchiglione.yaml`). Until you do, the 6-hour charts are never shown, because the dashboard looks for that option. The four generated YAML files and the generator are updated; a test checks that the helper options match the dashboard (#128)
- **examples**: the charts of the example dashboards show their vertical scale in metres with two decimals (it was hidden); the generator has a new option `--y-axis all|no-row|off` (default `all`) to hide it only in the side-by-side row of wide screens, where each chart is narrow, or everywhere. The default `all` was confirmed by the UX check at 1900 and 1280 px, where the scale is read and not clipped; at 850 px the row is too narrow with or without the scale, which the row threshold of a later version will address; `no-row` stays an option for cleaner charts (#129)
- **examples**: the English example dashboards are in English: headings, table headers, legend, source line, chart names and the period selector (`Last 6 hours`, `Last day`, `Last week`, `Last month`, tile `Period`) follow `--lang`; the Italian views are unchanged. **Before you update:** the English full view now selects the period with its own helper, `input_select.bacchiglione_chart_period` (new file `examples/helpers_bacchiglione_en.yaml`); if you use the English full view, create that helper, otherwise its charts are hidden. The Italian view keeps `input_select.bacchiglione_periodo_grafici`. A test fails if an Italian text appears in an English view (#130)
- **examples**: new view, in English and Italian, with the wind of the ARPAV weather station Chioggia - Sant'Anna (station code 300000114): wind speed, direction and a 24-hour history graph, from the sensors of a weather entry for that station. The page of the examples gives the station coordinates and its straight-line distance from the Bacchiglione gauges, says that the entity IDs in the file are examples to replace with yours, and that it is a land station, not a lagoon or sea-level measurement, with no claim about its position relative to the river mouth (#131)

### :bug: Bug Fixes
- **examples**: after the UX check on a real Home Assistant: in the side-by-side row of the river dashboards the chart headers use short station names ("P. Marchese", "Voltabarozzo", "S. Nicolò", ...) so they fit at 1280 px (the table keeps the full names); between 768 and about 1200 px some are still cut off, which the row threshold of a later version will address; the G2 label sits at the left end of its line, so it no longer overlaps G3 when the two thresholds are close; the wind speed tile of the Italian wind view is called "Velocità" so it fits on a phone
- **weather**: an update no longer creates the forecast and air-quality requests in advance. They ran one after the other anyway, so when the station request failed the others were never awaited and Python warned `coroutine '_fetch_forecast_data' was never awaited`. Each request is now created only when it runs, and when one fails the later ones are not created. The requests, their order, the error that starts the back-off and the availability of the entities are unchanged. The weather options flow had the same pattern with the three air-quality station lists: when ARPAV did not answer, the flow aborted with `cannot_connect` and left the other two requests pending; now they are not created, and the abort is unchanged. The tests fail with the old code, and the suite no longer shows any "was never awaited" warning
- **hydro**: a station ID with a control character around the digits (for example `0\x1f`, which `str.strip()` removes but `int()` does not) made `station_file` raise `ValueError` instead of `HydroParseError`; the validated, stripped ID is now the one turned into the file name. ARPAV's registry never publishes such IDs, so this only closes a gap that a fuzz test found

### :gem: Quality
- **tests**: the registry round-trip fuzz test no longer fails now and then: the parser turns a vowel and an apostrophe at the end of a word into the accent (`Nicolo'` becomes `Nicolò`, as intended), and the test compared the parsed name with the raw one, so it failed when Hypothesis generated a name such as `U’`. It now compares with `normalize_name`, so that case stays covered, and the failing input is kept as an explicit `@example`
- **tests**: the Home Assistant tests run on Home Assistant 2026.12.0 with `pytest-homeassistant` 2026.12.0, the test package that Home Assistant core now publishes, instead of `pytest-homeassistant-custom-component` 0.13.375 (Home Assistant 2026.10.4), which its maintainer declared broken from 2026.12 and cannot even load there (it imports `httpx` before Home Assistant installs its `httpx2` alias and uses `logger` internals removed in 2026.12). Helpers are imported from `pytest_homeassistant.common`; the respx pytest plugin is disabled (`-p no:respx`) as the package requires; the Pillow override of the test lock is no longer needed, because Home Assistant 2026.12.0 ships Pillow 13.0.0. Same 678 tests, all passing
- **hydro**: the device of a station deselected in the options is removed with `async_remove_device` instead of `async_update_device(remove_config_entry_id=...)`, which Home Assistant reports as deprecated (a device now belongs to a single config entry) and stops accepting in 2027.8.0. Same behaviour: the device and its entities of that station disappear, those of the other stations and of other entries stay; the test also checks that Home Assistant no longer logs the deprecation (#147)
- **tests**: on a POSIX system, as in CI, a test session that skips a module or a test now fails and lists what was skipped. The Home Assistant test modules skip themselves with `pytest.importorskip` when the test package is missing: if it were missing or renamed, they would disappear without an error and CI would stay green. A skip that is legitimate on Linux must be listed with its reason in `tests/conftest.py` (none at the moment); on Windows, where the Home Assistant tests cannot run, the guard is off. A new test fails if a file in `tests/` still names `pytest_homeassistant_custom_component`, and another runs a separate pytest session to check that the guard works. The device removal test now checks that the device of the same station (`hydro_287`) in another entry stays, the case that matters, instead of a station the entry never had. Comments in `pyproject.toml` and `tests.yml` and a paragraph of `SECURITY.md` no longer describe respx, the Pillow override and phcc as current. All tests passing, none skipped

### :wrench: Chores
- **release**: record 0.16.4 (Silver) in `[tool.arpav_meteo_idro.released]` and its release evidence in the evidence register; roadmap updated with 0.16.4 released and the rainfall context decided for 0.17.0

### :memo: Documentation
- **roadmap**: the research backlog also lists #61 (flood-peak travel times between Bacchiglione gauges) and #72 (observed southern lagoon and coastal water levels and wind), open explorations with no release attached
- **quality scale**: the exemption of `docs-supported-devices` gives the right reason: the integration creates service devices only, one per ARPAV station, with no hardware to list (it said "no devices", while the `devices` rule is done)

## [0.16.4] - 2026-12-06
### :lock: Security
- **supply chain**: the CI and security tooling locks (`requirements_ci.txt`, `requirements_security.txt`) install filelock 4.3.0 instead of 4.2.10, which has 30 known advisories published on 2026-12-05; the tooling is never installed in Home Assistant nor shipped in the release (#143)

### :gem: Quality
- **release**: the structural test of the release gate dry run also fails when `release.yml` loses its manual trigger (`workflow_dispatch`), without which the dry-run job can never run, or when the security gate job gets a condition that could skip it and make every dry run skip as well (#113, #132)

### :wrench: Chores
- **release**: the comment of the `gate-proof` dry-run job names both differences from the condition of the release job: the tag clause replaced by a manual run on a branch, and the `changelog` clause dropped because that job runs only on a tag; no condition changes (#114, #122)
- **release**: record 0.16.1 and 0.16.3 (Silver) in `[tool.arpav_meteo_idro.released]`; 0.16.1 had been left out because its post-release step was folded into the 0.16.2 one, which added only 0.16.2. A test now fails when a stable version of the changelog, other than the newest, is missing from that list. Release evidence for 0.16.1 and 0.16.3 added to the evidence register (#112, #121)

### :memo: Documentation
- **security docs**: gap G6 closed: a manual Release run on a throw-away branch with one vulnerable pin ([Release run 47548898287](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/47548898287)) failed the security gate and skipped the dry run, the changelog and the release, so nothing was published; the risk assessment (C15, R9, gap table), the security requirements (SR-14), the evidence register, the OWASP mapping (A08, CICD-SEC-9) and the tabletop exercise (F7) record it. CICD-SEC-1 and R13 record the tag ruleset `tags-maintainer-only` (active since 2026-12-05): only the maintainer can create, move or delete a tag, and the agents' App token cannot bypass it (#116, #144)
- **roadmap**: 0.16.3 recorded as released with its pull requests (#107, #99, #100, #98, #106, #108); new 0.16.4 consolidation section (milestone 0.16.4: #112-#117, #18); the strict-typing phase A item notes that the Lint job already runs mypy; 0.17.0 links its milestone and the new issues #118 and #119; strict typing (#7) moves to a 0.17.x section (#120)
- **security docs**: the OWASP mapping no longer lists #79 and #80 as open proposals (both shipped in 0.16.1); the risk assessment (R13) records that a manual run of the Release workflow started on a tag uses the workflow as it was at that tag, which has no gate up to 0.15.5; a new test checks that every line link from the security documentation to a workflow or to the integration's code points inside the file and, when the link names symbols, in its text or just before it, to lines that hold them; 39 links to the integration's code that had drifted are corrected (#115, #134)
- **examples**: a "Before you paste" section says that the river dashboards contain JavaScript (the `data_generator` of the ApexCharts card) that runs in the browser and must be reviewed like code, and that ApexCharts card and card-mod are third-party code the user must trust and keep updated; the README links to it. Closes gap G3 of the risk assessment (R6, R7) (#117, #135)
- **security docs**: the links of the OWASP mapping to lines of `release.yml` point to the right steps again (they had drifted, then moved by the `gate-proof` job of #99), and the risk assessment describes the G6 negative test with that job, which needs no tag (#111)
- **README**: reorganised for users: after the overview and the quick start come a gallery of the example dashboards with thumbnails, then short Rivers, Weather, Automations, Actions and Help sections; the reference material moved, unchanged, to `docs/rivers.md`, `docs/weather.md` and `docs/automations.md`, and the examples have their own page, `examples/README.md`, with pictures, what each view needs and how to add it (#110)
- **README**: the Credits section names Stefano Giraldo (@giraz82) for the Flow sensor of 0.16.2 (#76, #103, #109)

## [0.16.3] - 2026-11-30
### :lock: Security
- **weather, METAR**: the redirect restriction that #94 introduced for the hydrometric documents now applies to every request: weather observations, forecast bulletins, air quality, sky brightness and the setup lists of the ARPAV REST API, and the METAR reports and aerodrome search on aviationweather.gov. Redirects are followed by hand (`allow_redirects=False`), at most 5 hops, and every hop must keep scheme https, no userinfo and the host and port of the base URL of that kind of request (`api.arpa.veneto.it`, `meteo.arpa.veneto.it` for the hydrometric XML, `aviationweather.gov`); a redirect anywhere else is handled like any other failed request and the other host is never contacted. The check lives in one shared helper, `get_within_origins` in `http_limits.py`, and a test fails if a request bypasses it. As for the hydrometric documents, the 30 s timeout applies to each hop. Reported by Aikido in the review of #98 (#107)

### :gem: Quality
- **release**: a manual dry run of the publication gate (`gate-proof` job in `release.yml`, run with `workflow_dispatch` on a branch) evaluates the condition of the release job (security, quality tier and tests; without the tag and changelog clauses) and publishes, signs and uploads nothing; a test keeps the two conditions identical. It is the tool for gap G6, showing that a failing security gate blocks publication (#99)

### :wrench: Chores
- **ci**: the pinned `softprops/action-gh-release` carries its exact version comment (`v3.0.4`) instead of `v3`, which moved to v3.0.5 and made zizmor fail; the pinned commit is unchanged (#106)
- **release**: record 0.16.2 (Silver) in `[tool.arpav_meteo_idro.released]`; roadmap and release evidence updated for 0.16.2, and #98, #99 and #100 moved to 0.16.3 (#105)

### :memo: Documentation
- **security docs**: the security requirements, risk assessment, evidence register and OWASP mapping now record the weather and METAR back-off and the limit of 3 concurrent requests (requirement SR-8, gap G2) as implemented, and state that the daily brightness archive and the aerodrome search of the setup are outside that limit by choice; the OWASP mapping also records the redirect restriction of every request as met (A10, SR-18; #94, #107) (#100)
- **README**: opens with what the integration does, a screenshot of the Bacchiglione example dashboard, the main features for rivers and weather, how the project is built to be trusted, and a quick start with the My Home Assistant buttons; the quality section now says Silver instead of the old Bronze target (#98)

## [0.16.2] - 2026-11-29
### :rocket: Features and enhancements
- **hydro**: a **Flow** sensor (m³/s, `volume_flow_rate`) for the stations whose file holds a `PORTATA` series, which was parsed but not exposed; stations without one get no sensor, and a series made only of sentinels leaves the sensor unavailable, never 0. The discharge is updated even when the level of the same file is rejected, and the sensor is added on a later refresh when the station was unreadable at setup or starts publishing a discharge. Contributed by Stefano Giraldo (@giraz82) (#76, #103)
- **hydro**: in the hydrometric setup the rivers nearest to your Home Assistant home location are listed first, each with the distance of its nearest station, and the stations of the river show their distance as well; nothing is preselected and the order inside a river is unchanged. Without a home location the list stays alphabetical. The location is used only to sort the list, never logged or stored (#93)
- **weather**: in the weather setup the stations are listed nearest to your Home Assistant home location first, each with its distance ("Legnaro (Padova) – 8 km"), and a name that already contains the province is no longer shown with it twice ("Concadirame (Rovigo)" instead of "Concadirame (Rovigo) (Rovigo)"); nothing is preselected and, without a home location, the list stays alphabetical. Only the list changes: the unique ID, the title and the data of the entry, and the names of existing entities, are exactly as before. The location is used only to sort the list, never logged or stored (#97)

### :lock: Security
- **hydro**: the hydrometric documents are no longer fetched through blind redirects: `allow_redirects=False`, at most 5 hops followed by hand, and every hop must keep scheme https, no userinfo and the same host and port as the ARPAV base URL; a redirect anywhere else is handled like any other failed request (the last valid reading is kept; the setup and options flows report the service as unreachable). The size limit of #83 still applies to the final response. Closes the Aikido finding CodeAudit#1225290233 (#94)
- **supply chain**: the test lock now installs Pillow 13.0.0 instead of 12.3.0, which had 43 known advisories (test tooling only, never shipped): `requirements_test.overrides` replaces the pin that Home Assistant 2026.10.4 imposes through `pytest-homeassistant-custom-component`, the lock stays complete and hash-pinned, and CI installs and audits it without re-resolving. The Pillow waivers (`osv-scanner.toml`, `.github/pip-audit-ignore-test.txt`) are removed, so there are no accepted findings left (#88)
- **weather**: a failing ARPAV or METAR endpoint is no longer retried at every update: after the first failure (which still retries at the normal cadence) the weather update, and separately the METAR report, wait twice, four times and then eight times the interval (the METAR starts from its 10-minute minimum), with up to 20 % of random jitter and a ceiling of 30 minutes, and one success restores the normal schedule; while waiting no request is sent and the update fails exactly as the last attempt did (same message, same availability, including `no_station_data`). At most 3 weather and METAR requests run at once across all locations. The update interval of a healthy location is unchanged. Implements CRA requirement SR-8 (#95)

### :bug: Bug Fixes
- **weather**: a weather station that answers without any usable observation (empty answer, no rows, or only rows with no supported value) now fails the update with a clear, translated message (`no_station_data`: "The ARPAV station {station} returned no observations.") and its entities become unavailable until data return, instead of an internal `UnboundLocalError` at every update; the forecast is unavailable too while the station is silent, as before (#92)
- **weather**: the weather update no longer logs a warning ("Fetching data") on every update, i.e. every 5 minutes for each location; the message is now logged at debug level, so the warnings that matter stand out in the log (#90)
- **weather**: the list of nearby METAR aerodromes in the options flow is no longer always empty: the search area sent to aviationweather.gov now uses 4 decimals, because the service rejects longer coordinates with a 400 error (#96)
- **weather**: the Europe/Rome time zone used to compute the precipitation since midnight is now created once, when the integration is imported, instead of at every update; the values are unchanged (#101)

### :memo: Documentation
- **README**: the threshold-notification example now confirms the band for a number of minutes, ignores `stale`/`missing` data and readings older than 90 minutes (age computed from `source_observed_at`), and sends a "back below" message; new note on showing the moon phase next to the river levels; the Data updates section no longer claims that polling costs no database space: the Status sensor is written at every poll (288 states a day per station), the Water level sensor only on a new sample, with a test that counts the events (#91)

## [0.16.1] - 2026-11-28
### :gem: Quality
- **typing**: `mypy --strict` passes on the modules that do not import Home Assistant (`const.py`, `hydro.py`, `hydro_topology.py`, `provenance.py`, `thresholds.py`), phase A of the Platinum rule `strict-typing` (#7); no behaviour change (#73)

### :wrench: Chores
- **ci**: hassfest is pinned to the `2026.11.0` tag of `home-assistant/actions` instead of the moving `master` branch comment; the pinned commit is unchanged, and the Workflows (zizmor) check passes again (#84)
- **release**: record 0.16.0 (Silver) in `[tool.arpav_meteo_idro.released]`, so the quality-tier ratchet floor is now Silver; roadmap and release evidence updated for 0.16.0 (#71)

### :lock: Security
- **release**: the version line of `pyproject.toml` is written by Python instead of `sed`, so the tag name is never parsed as a program (#77)
- **release**: the release runner installs the runtime requirements as wheels only (`--only-binary=:all:`) (#78)
- **release**: the third-party changelog action runs in its own job with read-only permissions (#79)
- **ci**: the Scorecard workflow no longer has top-level permissions (`permissions: {}`); its job declares only the ones it needs (`contents: read`, `security-events: write`, `id-token: write`) (#80)
- **owasp mapping**: `docs/security/owasp-mapping.md` maps the existing controls to the OWASP Top 10 (2021), the OWASP Top 10 CI/CD Security Risks and ASVS 5.0 level 1 (with the requirement, file, trigger and required check of each), lists the required checks on `main` as reported by the maintainer's session, and links the open gaps (G2, G6, #82); documentation only
- **http**: every HTTP response of the integration is now read in chunks and the download is aborted as soon as it passes a size limit (5 MiB for the XML documents, 10 MiB for the JSON of the weather and METAR parts), instead of buffering the whole body first; a declared `Content-Length` over the limit is refused without reading. An oversized response is handled like any other failed request (the last valid reading is kept; the setup and options flows report the service as unreachable). Closes gap G1 of the risk assessment and requirement SR-3 (#83)
- **security documentation**: the security objectives are now written as numbered, testable requirements (`docs/security/security-requirements.md`, with the code, the test and the status of each; open ones are linked to the risk assessment gaps) and the design principles of the integration are documented (`docs/security/design-principles.md`); the OWASP SAMM level-1 baseline in `docs/security/evidence.md` was validated by the maintainer on 2026-11-21 (26 Yes, 3 Partial, 1 No) (#75)
- **risk assessment**: documented risk assessment (`docs/security/risk-assessment.md`: assets, trust boundaries, 13 risks with controls linked to code, tests and workflows, and open gaps with due dates) and a paper exercise of the vulnerability-handling process (`docs/security/exercises/`); `SECURITY.md` now says what a reporter can expect, when advisories are published, that HACS does not show them, and that the 5 MiB XML limit is checked after the download (#74)
- **supply chain**: `osv-scanner.toml` documents the 43 Pillow 12.3.0 advisories (test tooling pinned by `pytest-homeassistant-custom-component`, not shipped) that OpenSSF Scorecard reported, each with a reason and an expiry of 2027-02-28; `.github/pip-audit-ignore-test.txt` and `SECURITY.md` are aligned (#70)

## [0.16.0] - 2026-11-21
### :boom: Breaking Changes
- **hydro**: the manual station order is removed (deprecated in 0.15.5, #38). The **Manual order (station IDs)** field is gone from the setup and options forms, and the `legacy` and `manual` values of `display_order_source` no longer exist (it is now `topology` or `selection`). Existing hydrometric entries are migrated (config entry version 1.2: only the minor version changes, so a rollback to 0.15.5 still loads the entries): the saved order is dropped and the stations are shown in the verified river profile order, with the stations the profile does not cover after them in selection order. Dashboards that sorted on the `display_order` attribute keep working; a dashboard that relied on a manual order must be adjusted, or the river's profile reported as an issue. The `hydro_manual_order_deprecated` Repairs issue is deleted by the migration.

### :sparkles: New Features
- **hydro**: the water level sensor exposes the last 24 hours of samples (10 minutes apart) as `samples_24h`, a compact `[[iso_utc, value], ...]` list of at most 288 points, excluded from the Recorder; the example dashboards draw their 24-hour charts from it with the ApexCharts `data_generator`

### :white_check_mark: Tests
- **coverage**: tests for the archive schedules, the service entry-type check, the hydrometric flow errors and the unavailable hydrometric sensor close the Silver tier: every module is above 95 % and `test-coverage` is done in `quality_scale.yaml` (#5)
- **coverage**: tests for the weather request helpers, the JSON encoder and the forecast edge cases of `weather.py`, and for the import guards of `hydro_statistics.py`, raising both modules above 95 % for the Silver tier (#5)
- **config flow**: `aioclient_mock` tests for the weather helpers, flow and options flow, raising `config_flow.py` coverage above 95 % (#5)

### :memo: Documentation
- **security**: evidence register for the OpenSSF Best Practices criteria and a draft OWASP SAMM level-1 baseline (`docs/security/evidence.md`, #28); CRA scope decision, role assessment, reassessment triggers and disposition of the #18 checklist (`docs/security/cra-scope.md`); `SECURITY.md` states the scope and the response targets (acknowledgement within 7 days, triage within 2 weeks; internal targets, not SLAs) (#18)
- **examples**: map view of the hydrometric stations (`hydro_map_bacchiglione.yaml`, `_it`) built on the `latitude`/`longitude` attributes of the Status sensor, with README section; no integration code change (#20)
- **README**: `samples_24h` format and size limit; the hydrometric update interval (5 minutes) reviewed against ARPAV's publication batches and documented

### :wrench: Chores
- **weather**: all requests of the weather part (forecast, stations, air quality, brightness, METAR, config flow) use the shared Home Assistant session with a 30 s timeout instead of opening their own; quality scale rule `inject-websession` is done (#7)
- **ci**: test requirements are hash-pinned (`requirements_test.in` → `requirements_test.txt`, installed with `--require-hashes`), closing the Scorecard Pinned-Dependencies alerts
- **dev**: the unused development container and its setup scripts (`.devcontainer*.json`, `scripts/setup|upgrade|bootstrap|develop|specific-version|dev-branch`, `.vscode/`, `config/configuration.yaml`) are removed
- **release**: stable releases require the Home Assistant Quality Scale tier declared in `pyproject.toml` (`release_tier`), including measured per-module coverage: 0.16.0 Silver, 0.17.0 Gold. The tier is a ratchet that may only rise, checked by `scripts/check_quality_scale.py --ratchet` against the tiers of the published stable releases.
- **release**: every tag, beta and release candidate included, needs the Security workflow (gitleaks, bandit, pip-audit, zizmor, CodeQL) to pass on the tagged commit before anything is published; `security.yml` is now also callable (`workflow_call`).

### :bug: Bug Fixes
- **examples**: ApexCharts cards no longer carry their own `visibility`: a card hidden when the view loaded never drew when shown later (endless spinner after a period change on a phone). The conditions are now on the `vertical-stack` / `horizontal-stack` that group the charts
- **examples**: charts follow the width of their card instead of staying 300 px wide and clipping the newest data. **The example views now also require [card-mod](https://github.com/thomasloven/lovelace-card-mod)**
- **examples**: the last hour is drawn from `samples_24h` (a station whose level did not change still shows a line); two decimals in the chart header, time axis without seconds, subtle solid grid

## [0.15.5] - 2026-11-16
### :sparkles: New Features
- **hydro**: axis ceiling option (`station_id=metres`) for stations without GUARDIA thresholds: `chart_max_m` = ceiling, `chart_min_m` null, `axis_ceiling_source: user`; stations with thresholds ignore it (#2)
- **hydro**: station names show the accent (`Ponte San Nicolò` instead of `Ponte San Nicolo'`); entity IDs unchanged
- **examples**: the dashboard generator takes the axis maximum of stations without thresholds from `chart_max_m` (`--chart-max`)
- **diagnostics**: config entry diagnostics for weather and hydrometric entries; coordinates and municipality are redacted (#6)
- **hydro**: the devices of the stations deselected in the options are removed, and can be deleted by hand (#6)
- **hydro**: "Observed at" and "Level change" are disabled by default on new installations; existing entities keep their state (#6)
- **i18n**: user-facing errors (failed ARPAV requests, no readable station) are translated (en, it) (#6)

### :white_check_mark: Tests
- **coverage**: tests with recorded fixtures for the METAR client, the brightness archive, the coordinator, the weather entity, the sensors and the services; the Tests workflow now fails below 70 % coverage (`fail_under` in `pyproject.toml`) (#5)
- **hydro**: property-based fuzz tests (Hypothesis) for the ARPAV XML parser (#29)

### :memo: Documentation
- **README**: use cases (dashboard, threshold notifications, history import) and a longer troubleshooting section (#6)

### :warning: Deprecations
- **hydro**: manual station order is deprecated in 0.15.5. Home Assistant Repairs explains how to switch to automatic ordering before removal in 0.16.0 (#38).

### :bug: Bug Fixes
- **hydro**: `parse_instant` accepts only 12 ASCII digits; truncated or unpadded instants such as `20261115080` were silently read as a wrong time (#29)

## [0.15.2] - 2026-11-15
### :sparkles: New Features
- [`07ddec1`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/07ddec11d69be83888f50818c3eeb7b5d2a892a4) - **hydro**: archive action returns a report (hours per level sensor) and logs it *(commit by [@UMMgl](https://github.com/UMMgl))*


## [0.15.1] - 2026-11-15
### :sparkles: New Features
- [`c934ba8`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/c934ba84ac775a770e982bb2f7d09c96f0193b61) - **hydro**: normalized chart scale, example dashboard, credits *(commit by [@UMMgl](https://github.com/UMMgl))*


## [0.15.0] - 2026-11-15
### :sparkles: New Features
- [`8798ac8`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/8798ac8caf12986760bca1a63da560de66c56a4d) - **hydro**: ARPAV hydrometric stations (levels, thresholds, trend, history) *(commit by [@UMMgl](https://github.com/UMMgl))*

### :bug: Bug Fixes
- [`bb1f117`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/bb1f1170f2579eeeac810ed1ee530d1d829b5a02) - **deps**: update dependency pytz to v2026.5 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`5e326ad`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/5e326ad5acffda7c96759d6a45f5bee2a6899a3c) - pass hassfest, HACS validation and the HA test harness *(commit by [@UMMgl](https://github.com/UMMgl))*

### :wrench: Chores
- [`e1a89d7`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/e1a89d77dec83de8032e2eece671aa621a853a1b) - **deps**: update dependency ruff to v0.16.4 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`d798f44`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/d798f442b18fa136411b3ace481760ec9c3381bb) - **deps**: update dependency homeassistant to v2026.8.3 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`1776e7d`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/1776e7d320a14d99873815e483b7947563c05f70) - **deps**: update dependency ruff to v0.16.7 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`142a2b1`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/142a2b188f1444ca49ccf980f4d2ad001728f516) - **deps**: update dependency homeassistant to v2026.9.2 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`c422716`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/c422716f307d0ccfd0fe5e372e5b13211c2dade6) - **deps**: update dependency ruff to v0.17.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`fcfe488`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/fcfe488b69826a9767f47fe2cf701234db799c67) - **deps**: update dependency pre-commit to v4.7.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`79d9e18`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/79d9e1827ddc44f663fdbcc17bbf906ec89f5f66) - **deps**: update dependency mypy to v2.4.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`2a2b451`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/2a2b451a44f75ca1248fb1817c945a890a4d62d0) - **deps**: update dependency homeassistant to v2026.10.2 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`a208b5e`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/a208b5ebf09983c5db3d0a2804e0840b83bad074) - fork licensing (Apache-2.0 for changes, BSD-3-Clause kept for original code) *(commit by [@UMMgl](https://github.com/UMMgl))*
- [`e00431d`](https://github.com/UMMgl/ha-arpav-meteo-idro/commit/e00431db30743974225543331ecb8ef909462e29) - **fork**: rename to ARPAV Meteo e Idro (domain arpav_meteo_idro) *(commit by [@UMMgl](https://github.com/UMMgl))*


## [0.14.0] - 2026-08-19
### :sparkles: New Features
- [`dcd2b8e`](https://github.com/davidecavestro/arpa-veneto-weather/commit/dcd2b8efd07c1dc98b371e5da1c66dcbb80588d2) - let the day condition come from an aerodrome too


## [0.13.0] - 2026-08-19
### :sparkles: New Features
- [`f28dfe4`](https://github.com/davidecavestro/arpa-veneto-weather/commit/f28dfe4cb5762ce13ce6ff60b0a256066cfe44f8) - add leaf wetness sensor
- [`b4beb36`](https://github.com/davidecavestro/arpa-veneto-weather/commit/b4beb367e6359d00e4a364b9d08482ab1acf9716) - expose where every observation comes from
- [`98cdfef`](https://github.com/davidecavestro/arpa-veneto-weather/commit/98cdfefa4fd1b30b9936a052ea7f5c4d8a91b18a) - optionally complete the data with METAR observations
- [`6f19000`](https://github.com/davidecavestro/arpa-veneto-weather/commit/6f19000be9b539a48503a09e2935b088fb02371b) - optionally archive the night sky brightness as statistics

### :bug: Bug Fixes
- [`77360b0`](https://github.com/davidecavestro/arpa-veneto-weather/commit/77360b03749abf7f5316df6e9f462e922bd11e5d) - name the precipitation probability sensor, fix Italian pressure typo
- [`7f77d2c`](https://github.com/davidecavestro/arpa-veneto-weather/commit/7f77d2c754d2995ef434b19ac3f4dbad57e63555) - use valid sensor device classes, add icons
- [`3a10d11`](https://github.com/davidecavestro/arpa-veneto-weather/commit/3a10d11014317b23335e257a0af139a69245c24a) - apply the custom sky thresholds actually configured
- [`f6109c5`](https://github.com/davidecavestro/arpa-veneto-weather/commit/f6109c57747a8cb45111cf9a149b02231edc74b3) - make the refresh_data service work
- [`bfdfe3b`](https://github.com/davidecavestro/arpa-veneto-weather/commit/bfdfe3b84a853ecb48cf971fd8d8b8499e522288) - report the real daily temperature extremes


## [0.12.4] - 2026-08-17
### :bug: Bug Fixes
- [`b68d0f9`](https://github.com/davidecavestro/arpa-veneto-weather/commit/b68d0f995e23cdaa62f1527ef2c56c6750188be5) - avoid crash when no night sky brightness reading is available
- [`c43f3eb`](https://github.com/davidecavestro/arpa-veneto-weather/commit/c43f3eb4cc481b52334d4b30f88ad9f21a2f8c2c) - return valid Home Assistant weather conditions

### :wrench: Chores
- [`5e0cb0d`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5e0cb0d811c9405c071081d13be8cd90de95cc4b) - **deps**: update dependency ruff to v0.16.3 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`d8fe072`](https://github.com/davidecavestro/arpa-veneto-weather/commit/d8fe072fdcffce575285d9cc3607519d0129a9e1) - **deps**: update dependency mypy to v2.3.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`a12dab3`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a12dab3803036dbe0ca6458fabf850b04fb83532) - **deps**: update dependency homeassistant to v2026.8.2 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*


## [0.12.3] - 2026-08-12
### :bug: Bug Fixes
- [`dc94568`](https://github.com/davidecavestro/arpa-veneto-weather/commit/dc94568517c5184f5a19aef8ffcd07a2ee8acefc) - forecast today precipitation proabbility is unknown *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`693e750`](https://github.com/davidecavestro/arpa-veneto-weather/commit/693e750fb55dde291f70fd244cbe92787c47f93a) - precipitation probability unknown on sensor when it should be 0 *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`435e19a`](https://github.com/davidecavestro/arpa-veneto-weather/commit/435e19ab29ec399851bf56606d406c4618bb212b) - **deps**: update dependency pre-commit to v4.6.2 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`5f1406e`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5f1406e91e9ad6c4e3233f169fc4158e82e9e06a) - **deps**: update dependency ruff to v0.16.2 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`b10ca3d`](https://github.com/davidecavestro/arpa-veneto-weather/commit/b10ca3d578f98bfee8a205e95e346d9294f0208b) - **deps**: update dependency homeassistant to v2026.8.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*


## [0.12.2] - 2026-08-11
### :bug: Bug Fixes
- [`4329875`](https://github.com/davidecavestro/arpa-veneto-weather/commit/432987500db1875c9a7aaa4428e2f6de668902c7) - Unknown is shown for the precipitation probability sensor *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.12.1] - 2026-08-10
### :bug: Bug Fixes
- [`62c85e6`](https://github.com/davidecavestro/arpa-veneto-weather/commit/62c85e650db23b2416e954cd70a6cb211c47a843) - current condition not computed from sensors by default *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.12.0] - 2026-08-09
### :sparkles: New Features
- [`0fedfa1`](https://github.com/davidecavestro/arpa-veneto-weather/commit/0fedfa13bcb1c2f4c52d288b775174d21eceb22d) - compute current conditions by default *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.11.0] - 2026-08-04
### :bug: Bug Fixes
- [`eba387c`](https://github.com/davidecavestro/arpa-veneto-weather/commit/eba387c377e4f668115501e01806ec9bcf6e4a7c) - **deps**: update dependency pytz to v2026.3.post1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`b23a1f1`](https://github.com/davidecavestro/arpa-veneto-weather/commit/b23a1f1aa01cc69b7d41b97c22433ab203391157) - sensors should have state_class=measurement to enable statistics *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`16cd3ee`](https://github.com/davidecavestro/arpa-veneto-weather/commit/16cd3ee3f654d554f3d4db865e1524e5c1c91f0c) - **deps**: update dependency homeassistant to v2026.7.4 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`ac8356c`](https://github.com/davidecavestro/arpa-veneto-weather/commit/ac8356cb52a1e2b2fdeb9d43de65346d2efc90f8) - **deps**: update actions/checkout action to v7 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`bbcfb52`](https://github.com/davidecavestro/arpa-veneto-weather/commit/bbcfb5293c1f55b41a43a30bd62eb00544fbb75f) - **deps**: update actions/setup-python action to v7 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`bff7496`](https://github.com/davidecavestro/arpa-veneto-weather/commit/bff749691152f8da16d3d19606b8ea93deabd5ea) - **deps**: update dependency mypy to v2.3.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`a37ed84`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a37ed849a4af2501e76d867bd7ef472cadcaeea4) - **deps**: update dependency colorlog to v6.12.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`fc50575`](https://github.com/davidecavestro/arpa-veneto-weather/commit/fc50575cd52cde273e8806ebad3ca0ef80b0ed31) - **deps**: update dependency ruff to v0.16.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`5badc2f`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5badc2fd433a4f2a443292bd5f6ff7ba2f3ff5f8) - **deps**: update dependency pre-commit to v4.6.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*


## [0.10.1] - 2026-08-03
### :bug: Bug Fixes
- [`de4c6d5`](https://github.com/davidecavestro/arpa-veneto-weather/commit/de4c6d5866367fef978c101feff675d8102a1274) - lost icons on forecasts - [#43](https://github.com/davidecavestro/arpa-veneto-weather/pull/43) *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`a356ef3`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a356ef36af5a60d005eb91dc84d25d6e25b5d248) - lint broken on CI *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`4e93fb0`](https://github.com/davidecavestro/arpa-veneto-weather/commit/4e93fb0836850a5be6b840ac27f567089eaef46d) - **deps**: update dependency homeassistant to v2026.6.3 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`06789c0`](https://github.com/davidecavestro/arpa-veneto-weather/commit/06789c0736346edcb96efcde2c296f65d87232e4) - **deps**: update dependency ruff to v0.15.17 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`83bbdad`](https://github.com/davidecavestro/arpa-veneto-weather/commit/83bbdad2878d3125a79e7b82baaf1111fb706b99) - devocontainer setup is broken *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.10.0] - 2026-06-13
### :bug: Bug Fixes
- [`ad6836c`](https://github.com/davidecavestro/arpa-veneto-weather/commit/ad6836c8e1d95f89431628cfcc7c8d83accf2f74) - lint failure for UTC *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`2a0f842`](https://github.com/davidecavestro/arpa-veneto-weather/commit/2a0f8428a4d667370e601ab37cf76a16fcd71670) - strenghten air quality data gathering *(PR [#30](https://github.com/davidecavestro/arpa-veneto-weather/pull/30) by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`a54e49b`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a54e49b137456fe34ace51962fbb89b85d20ab6c) - better dev UX *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`e719b7d`](https://github.com/davidecavestro/arpa-veneto-weather/commit/e719b7d2aeb1c9a24a59de9fabfc2c472d497892) - update linting *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`3eec314`](https://github.com/davidecavestro/arpa-veneto-weather/commit/3eec314ff7441c4bf454858b578ee747824a0e57) - **deps**: update dependency homeassistant to v2026.6.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`ec1cf24`](https://github.com/davidecavestro/arpa-veneto-weather/commit/ec1cf2460b13859a06f49409166872579cc0a0a7) - **deps**: update actions/checkout action to v6.0.3 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`8ea6b20`](https://github.com/davidecavestro/arpa-veneto-weather/commit/8ea6b2083413740352b343fa08b849fa06ce6edb) - **deps**: update dependency ruff to v0.15.16 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`19faadf`](https://github.com/davidecavestro/arpa-veneto-weather/commit/19faadffae887fa9a4887007366c97d1eebbeb66) - lint for python 3.14 *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`ef4233e`](https://github.com/davidecavestro/arpa-veneto-weather/commit/ef4233e223a48afb055b4bbb2c9bcc24622f9246) - **deps**: update dependency mypy to v2.1.0 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`806b593`](https://github.com/davidecavestro/arpa-veneto-weather/commit/806b5938b73cbdaa2fb4fed1c1c7cd86be483e5f) - use uv for dev *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`985020a`](https://github.com/davidecavestro/arpa-veneto-weather/commit/985020a58501d319a4ac9c92c18a4719bccfad0d) - update dev toools *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`4f4c0d3`](https://github.com/davidecavestro/arpa-veneto-weather/commit/4f4c0d36ae74d694575b8898323dcd3048e3b37b) - add state_class to sensors *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.9.0] - 2026-05-10
### :wrench: Chores
- [`a9e91aa`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a9e91aa8ce01d3bf4524220928b9ccc1ba54857a) - **deps**: update dependency pip to v26 [security] *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`0dca235`](https://github.com/davidecavestro/arpa-veneto-weather/commit/0dca2352b76620c50443c4f093592f59d8a7d669) - **deps**: update stefanzweifel/git-auto-commit-action action to v7 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`58905d5`](https://github.com/davidecavestro/arpa-veneto-weather/commit/58905d5f14d618317273168d2386f183b72f824c) - **deps**: update dependency colorlog to v6.10.1 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`a4dba77`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a4dba779f988e79234b0f339a1e296e0a6b06790) - **deps**: update softprops/action-gh-release action to v3 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`43ab40b`](https://github.com/davidecavestro/arpa-veneto-weather/commit/43ab40ba1c6ec3219f55f3377d997a1b5b59ab20) - **deps**: update actions/setup-python action to v6 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`3e495f4`](https://github.com/davidecavestro/arpa-veneto-weather/commit/3e495f428f122cd4faa2e0371e857256627f71ad) - **deps**: update actions/checkout action to v6 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`41cb42e`](https://github.com/davidecavestro/arpa-veneto-weather/commit/41cb42ef93bced7d18ce34f5c239aa39b0e3c32b) - **deps**: update dependency ruff to v0.15.12 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`948d237`](https://github.com/davidecavestro/arpa-veneto-weather/commit/948d2374d6561b6e7dcda6838b0d1187ab63de07) - **deps**: update dependency pytz to v2026 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`9460ac4`](https://github.com/davidecavestro/arpa-veneto-weather/commit/9460ac4b361748a94b246c824733ba9f456036ef) - **deps**: update mcr.microsoft.com/vscode/devcontainers/python docker tag to v3.14 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`a5f513f`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a5f513ff4950fe98435250b2825d5279714b841a) - separate dev deps from runtime ones *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`66798fb`](https://github.com/davidecavestro/arpa-veneto-weather/commit/66798fb44eac7a8037d732ba576e52d89f2c8071) - stick to ha 2026.4.4 *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.8.1] - 2026-05-09
### :bug: Bug Fixes
- [`d4af3dc`](https://github.com/davidecavestro/arpa-veneto-weather/commit/d4af3dcd1b95c274d47a2284d86fb0b7bed0b531) - skip air quality broken responses (mitigates [#23](https://github.com/davidecavestro/arpa-veneto-weather/pull/23)) *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`640e668`](https://github.com/davidecavestro/arpa-veneto-weather/commit/640e668c3784a81d00922df4c3d59e9f2ce49879) - **deps**: update dependency python to 3.14 *(commit by [@renovate[bot]](https://github.com/apps/renovate))*
- [`1a061fc`](https://github.com/davidecavestro/arpa-veneto-weather/commit/1a061fc5c61ff7274476732a5ecd6b44fcc38d29) - update debug cfg *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.8.0] - 2026-03-01
### :sparkles: New Features
- [`e1b6082`](https://github.com/davidecavestro/arpa-veneto-weather/commit/e1b6082d22979a25afecd7270d7dbd12a11687b0) - expose PM10, PM2.5 and Ozone sensors as per [#10](https://github.com/davidecavestro/arpa-veneto-weather/pull/10) *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.7.0] - 2025-09-24
### :sparkles: New Features
- [`5ba99ec`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5ba99ec9e983f1bf38ce4392fd1f64d6ad4793a0) - add pressure sensor *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :bug: Bug Fixes
- [`e1e892e`](https://github.com/davidecavestro/arpa-veneto-weather/commit/e1e892e20d2fc1b036248a63b438e832832e0697) - force precipitation probability to int *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`c0cbb29`](https://github.com/davidecavestro/arpa-veneto-weather/commit/c0cbb294ec53dc9dbf8add5ac0eef7622c180ee3) - change device info to service *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`4892ef4`](https://github.com/davidecavestro/arpa-veneto-weather/commit/4892ef4dba9782598ed0975245ed956fb9948508) - use Rome timezone to compute precipitations since midnight (see #8)  *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.6.0] - 2025-09-19
### :sparkles: New Features
- [`fafb4dc`](https://github.com/davidecavestro/arpa-veneto-weather/commit/fafb4dc97e2860a3dc43f0064608be73c0159bfc) - expose cumulative precipitation plus hourly intensity *(PR [#8](https://github.com/davidecavestro/arpa-veneto-weather/pull/8) by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`f405c99`](https://github.com/davidecavestro/arpa-veneto-weather/commit/f405c997e2e12c692c37cac4ed4408af94c7fe30) - beef up docs *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`e9704e5`](https://github.com/davidecavestro/arpa-veneto-weather/commit/e9704e5adedfae8e051bbb08726abd608e0a5dd9) - add missing deps to devcontainer *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`cfda9c9`](https://github.com/davidecavestro/arpa-veneto-weather/commit/cfda9c91e0719889ca3dddaf19bde42a313e0064) - use python 3.13 for linting *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.5.4] - 2025-09-14
### :bug: Bug Fixes
- [`f753a38`](https://github.com/davidecavestro/arpa-veneto-weather/commit/f753a38718cfdf9c6a05e97f59fc740efca0d3f8) - possible NPW on condition detection for missing data *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`accb82a`](https://github.com/davidecavestro/arpa-veneto-weather/commit/accb82aacbc5637a380e028158b08039b742f70e) - bump up HA version on requirements and switch to Trixie for dev *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.5.3] - 2025-09-03
### :wrench: Chores
- [`5ca9a97`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5ca9a971b81c7b1eee5b9641c57d5b948ec080e9) - add device *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.5.2] - 2025-09-03
### :wrench: Chores
- [ 40a5d3 ](https://github.com/davidecavestro/arpa-veneto-weather/commit/40a5d3cf5cc8538664134488106f0947aa299fbb) - set custom thresholds with NumberSelector *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [ 4e9473 ](https://github.com/davidecavestro/arpa-veneto-weather/commit/4e9473f6b200c831d79fd7c6f9ab37a4df379e81) - use visibility to determine fog, wind for windy *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.5.1] - 2025-09-01
### :bug: Bug Fixes
- [`2116408`](https://github.com/davidecavestro/arpa-veneto-weather/commit/211640846471236488f7d588d2c07179a5f38651) - sky status from sensors broken during night *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.5.0] - 2025-09-01
### :sparkles: New Features
- [`7128e27`](https://github.com/davidecavestro/arpa-veneto-weather/commit/7128e2740ae0caf16c7e381344d05372028d3297) - compute current sky state from available sensors *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.4.0] - 2025-06-17
### :sparkles: New Features
- [`ea5c663`](https://github.com/davidecavestro/arpa-veneto-weather/commit/ea5c663d52eeb333f500acfc2fd33ba24936899f) - optionally expose raw sensor data *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.3.0] - 2025-06-15
### :wrench: Chores
- [`76ca91b`](https://github.com/davidecavestro/arpa-veneto-weather/commit/76ca91b7ab6de97e16935c436d6c9cb6092792e4) - add iot_class and integration_type to manifest *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`a7098bc`](https://github.com/davidecavestro/arpa-veneto-weather/commit/a7098bc55df3dd196922d2c464e84a41d396d0b1) - remove version from manifest *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`caa9654`](https://github.com/davidecavestro/arpa-veneto-weather/commit/caa965413c927dba514f277b4aa020fd189bb7c7) - restore version into manifest.json for dev time *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`06b1312`](https://github.com/davidecavestro/arpa-veneto-weather/commit/06b1312643cfe108b4a995048bbb7cebced717c5) - remove the iot_class attribute *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`dfdadc0`](https://github.com/davidecavestro/arpa-veneto-weather/commit/dfdadc08e165fbd5d1366bb7629c097bbd691804) - add forecast_reliability weather_description attrs to internal forecast representation *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`5a755aa`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5a755aa4da13aac2ed2bebb230c6f4bc7f549b83) - add precipitation_description attr to internal forecast representation *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.7] - 2025-01-18
### :bug: Bug Fixes
- [`da879b4`](https://github.com/davidecavestro/arpa-veneto-weather/commit/da879b47cf8469d2151a97769805890b9b3a1f6e) - use the mean temp when exposing twice-daily ranges as daily forecasts *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`c055574`](https://github.com/davidecavestro/arpa-veneto-weather/commit/c0555748d8341148825045302e0e9f6732eedf51) - add hacs validation *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`39a60bb`](https://github.com/davidecavestro/arpa-veneto-weather/commit/39a60bb5cee6eded1bb17608f43f9b43dcc68a2f) - validate HACS just on-demand until some brand img is properly published *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.6] - 2025-01-17
### :bug: Bug Fixes
- [`af193f3`](https://github.com/davidecavestro/arpa-veneto-weather/commit/af193f33afd715dc549247cab3dac5dde2c135c8) - [#3](https://github.com/davidecavestro/arpa-veneto-weather/pull/3) provide min/max temp just when available *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.5] - 2025-01-15
### :bug: Bug Fixes
- [`de68889`](https://github.com/davidecavestro/arpa-veneto-weather/commit/de68889368aaa636515052effa194c450a734271) - missing forecast due to lack of temperature data [#3](https://github.com/davidecavestro/arpa-veneto-weather/pull/3) *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.4] - 2025-01-02
### :bug: Bug Fixes
- [`9f0ef59`](https://github.com/davidecavestro/arpa-veneto-weather/commit/9f0ef59a19cfb161ffbd046eec0c76d642f94dec) - support UV expressed in w/m2 *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.3] - 2025-01-02
### :bug: Bug Fixes
- [`5f838f2`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5f838f27b2291906860a5a44f9b9db1b57cd8a75) - support UV expressed in w/m2 *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.2] - 2025-01-01
### :bug: Bug Fixes
- [`038ac61`](https://github.com/davidecavestro/arpa-veneto-weather/commit/038ac6184440a6c1362b102928df6a57748aeb1a) - temperature. visibility and precipitation missing from weather entity *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`7b62d73`](https://github.com/davidecavestro/arpa-veneto-weather/commit/7b62d73605666b362f75cab6a605d4b4e5268467) - typo on visibility IT translation *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`1a14c61`](https://github.com/davidecavestro/arpa-veneto-weather/commit/1a14c61f71b688f8f1dc66b7984207b5e1a747af) - uv index from data in MJ/m2 is wrong *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`4d8aaa8`](https://github.com/davidecavestro/arpa-veneto-weather/commit/4d8aaa8de679a356e4a3ba6494f95739234e1a2c) - code cleanup *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.1] - 2024-12-15
### :bug: Bug Fixes
- [`dec3666`](https://github.com/davidecavestro/arpa-veneto-weather/commit/dec3666e6213bf6f3db310beab9afb3cb9c053b7) - UV index unit of measure *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.2.0] - 2024-12-14
### :sparkles: New Features
- [`7e52aba`](https://github.com/davidecavestro/arpa-veneto-weather/commit/7e52aba5ffc1192c49b4afa750491fb8aacec123) - add uv_index and refine unit of measures for sensors *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.1.2] - 2024-12-08
### :bug: Bug Fixes
- [`5f1bdc2`](https://github.com/davidecavestro/arpa-veneto-weather/commit/5f1bdc21ec095418037b96c2e8b0f6a5aa145b8f) - wrong UM for weather entity wind speed and visibility *(commit by [@davidecavestro](https://github.com/davidecavestro))*

### :wrench: Chores
- [`190f5f1`](https://github.com/davidecavestro/arpa-veneto-weather/commit/190f5f144aca5088f4c2e8a3344c5c1169b424c9) - docs reformat *(commit by [@davidecavestro](https://github.com/davidecavestro))*
- [`1d0fb15`](https://github.com/davidecavestro/arpa-veneto-weather/commit/1d0fb15d093f2774995ac7f6910eead205e99cce) - refine hacs docs *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.1.1] - 2024-12-08
### :bug: Bug Fixes
- [`87ffbc3`](https://github.com/davidecavestro/arpa-veneto-weather/commit/87ffbc33688db1798c9b012628634f8199da5a91) - wrong unit of measure on sensors *(commit by [@davidecavestro](https://github.com/davidecavestro))*


## [0.1.0] - 2024-12-08
### :sparkles: New Features
- [`8db02ca`](https://github.com/davidecavestro/arpa-veneto-weather/commit/8db02cac3d41bbdf7fda670130e2b22103d8b38f) - expose forecast and current conditions from arpav rest api *(commit by [@davidecavestro](https://github.com/davidecavestro))*

[0.1.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.0.0...0.1.0
[0.1.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.1.0...0.1.1
[0.1.2]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.1.1...0.1.2
[0.2.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.1.2...0.2.0
[0.2.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.0...0.2.1
[0.2.2]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.1...0.2.2
[0.2.3]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.2...0.2.3
[0.2.4]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.3...0.2.4
[0.2.5]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.4...0.2.5
[0.2.6]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.5...0.2.6
[0.2.7]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.6...0.2.7
[0.3.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.2.7...0.3.0
[0.4.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.3.0...0.4.0
[0.5.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.4.0...0.5.0
[0.5.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.5.0...0.5.1
[0.5.3]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.5.2...0.5.3
[0.5.4]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.5.3...0.5.4
[0.6.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.5.4...0.6.0
[0.8.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.7.0...0.8.0
[0.8.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.8.0...0.8.1
[0.9.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.8.1...0.9.0
[0.10.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.9.0...0.10.0
[0.10.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.10.0...0.10.1
[0.11.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.10.1...0.11.0
[0.12.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.11.0...0.12.0
[0.12.1]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.12.0...0.12.1
[0.12.2]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.12.1...0.12.2
[0.12.3]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.12.2...0.12.3
[0.12.4]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.12.3...0.12.4
[0.13.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.12.4...0.13.0
[0.14.0]: https://github.com/davidecavestro/arpa-veneto-weather/compare/0.13.0...0.14.0
[0.15.0]: https://github.com/UMMgl/ha-arpav-meteo-idro/compare/0.14.0...0.15.0
[0.15.1]: https://github.com/UMMgl/ha-arpav-meteo-idro/compare/0.15.0...0.15.1
[0.15.2]: https://github.com/UMMgl/ha-arpav-meteo-idro/compare/0.15.1...0.15.2
