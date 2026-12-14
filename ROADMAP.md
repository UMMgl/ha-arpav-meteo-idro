# Roadmap

Planned work, grouped by release and delivered one pull request each. Dates are
indicative. Quality items refer to the
[Home Assistant Quality Scale](docs/quality_scale.md); the minimum tier a stable
release must reach is enforced in CI and can only go up (`release_tier` ratchet,
see 0.16.0).

Already delivered and not repeated below: automatic upstream-to-downstream
ordering for all multi-station water bodies (see
[coverage and sources](docs/hydro_topology.md)), the per-station axis ceiling
option, and the Bronze tier plus the Gold quick wins (diagnostics, stale devices,
disabled-by-default entities, exception translations).

## 0.16.0 – Silver and release security (released 2026-11-21)

Minimum release tier: **Silver**.

- [x] **Every sample in charts (usually 10 minutes apart).** The level sensor exposes the last 24 hours
  of samples as an attribute (excluded from the Recorder) and the example
  dashboards draw them ([#57](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/57)).
- [x] **Map example** of the hydrometric stations
  ([#20](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/20), PR [#59](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/59)).
- [x] **Hash-pinned test requirements** and removal of the unused development
  container ([#62](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/62)).
- [x] **Shared web session in the weather part** (`inject-websession`, first half of
  [#7](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/7), PR [#60](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/60)).
- [x] **Remove the manual station order**, with migration of existing entries
  ([#38](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/38), PR [#64](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/64)).
- [x] **Test coverage above 95% for every module**, coverage report in the Tests
  workflow (`test-coverage`,
  [#5](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/5), PRs [#60](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/60),
  [#66](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/66), [#67](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/67)).
- [x] **Release security gate:** the security workflow must pass on the tagged
  commit before anything is published, beta tags included; the minimum quality
  tier is read from a versioned `release_tier` setting that cannot be lowered
  ([#65](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/65)).
- [x] **Security evidence register** with the OpenSSF Passing criteria and a draft
  OWASP SAMM level 1 baseline, and the written CRA scope decision
  ([#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28),
  [#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18), PR [#58](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/58)).

## 0.16.2 – Hydro discharge, nearer-first setup lists, weather resilience (released 2026-11-29)

Minimum release tier: **Silver**.

- [x] **Flow sensor** (m³/s) for the hydrometric stations that publish a discharge
  ([#76](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/76), [#103](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/103)).
- [x] **Nearest-first setup lists:** hydrometric rivers and stations ([#93](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/93)) and
  weather stations, province shown once ([#97](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/97)), ordered by distance from the
  Home Assistant home location.
- [x] **Safer HTTP handling:** no blind redirects when fetching ARPAV documents
  ([#94](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/94)); back-off with jitter and a concurrency limit for weather and METAR
  requests, requirement SR-8 / gap G2 ([#95](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/95)); Pillow 13.0.0 in the test lock,
  no accepted findings left ([#88](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/88)).
- [x] **Weather fixes:** a station without observations is reported instead of
  failing with an internal error ([#92](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/92)); no warning at every update ([#90](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/90));
  METAR aerodrome search works again ([#96](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/96)); the Europe/Rome time zone is
  created once ([#101](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/101)).
- [x] **README:** robust threshold notification example, moon phase note and database
  write rate ([#91](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/91)).

## 0.16.3 – Release gate proof, redirects, documentation (released 2026-11-30)

Minimum release tier: **Silver**.

- [x] **Redirects kept on their own origin for every request** (weather, METAR,
  ARPAV REST API), not only the hydrometric documents ([#107](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/107)).
- [x] **Release gate dry-run job** that proves the gate without publishing, tool for
  gap G6 ([#99](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/99)).
- [x] **Record G2 / SR-8 as implemented** in the security documentation ([#100](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/100)).
- [x] **README pitch**, dashboard screenshot and quick start ([#98](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/98)).
- [x] Exact version comment for the pinned release action ([#106](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/106)); release
  preparation ([#108](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/108)).

## 0.16.4 – Consolidation (released 2026-12-06)

Minimum release tier: **Silver**. Published as its own release (decided on
2026-11-30). Milestone
[0.16.4](https://github.com/UMMgl/ha-arpav-meteo-idro/milestone/5). No new features and no migrations.

- [x] **README for users:** reorganised README, gallery of the example dashboards,
  reference pages in `docs/` ([#110](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/110)); credits for the Flow sensor ([#109](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/109)).
  Already on `main`.
- [x] **Strict typing, phase A:** the modules that do not import Home Assistant
  (`const`, `hydro`, `hydro_topology`, `provenance`, `thresholds`) pass
  `mypy --strict`, and the Lint job runs it.
- [x] **Post-release bookkeeping** for 0.16.3, and 0.16.1, which was never recorded,
  with a test that no stable release is left out ([#112](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/112), PR [#121](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/121)).
- [x] **Follow-ups of the review of #99:** the test requires the
  `workflow_dispatch` trigger ([#113](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/113)); the `gate-proof` comment names the dropped
  `changelog` clause, a workflow change ([#114](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/114), PR [#122](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/122)); security documentation
  line links and G6 method ([#111](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/111), merged), then what is left ([#115](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/115)).
- [x] **Negative proof of the release gate** (gap G6), run by the maintainer on a
  throw-away branch, and recorded ([#116](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/116)).
- [x] **Gap G3:** note on the JavaScript of the example dashboards and on the
  third-party cards they need ([#117](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/117)).
- [ ] **Vulnerability handling:** the tabletop exercise is done
  (`docs/security/exercises/`, 0.16.1); close
  [#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18) once G6 is recorded.

## 0.16.5 – Examples checked on Home Assistant, test and supply-chain hardening (released 2026-12-13)

Minimum release tier: **Silver**. Milestone 0.16.5. Minimum Home Assistant 2026.8.0.

- [x] **Example dashboards:** last 6 hours, vertical scale in metres, English views,
  wind view, then the fixes from the check on a real Home Assistant (#133, #136,
  #140, #142, #159).
- [x] **Home Assistant 2026.12:** tests on `pytest-homeassistant`, `async_remove_device`,
  minimum 2026.8.0 (#149, #150, #155); no test can be skipped silently (#154).
- [x] **Bug fixes:** weather requests no longer left pending (#153); station IDs with
  control characters (#158); two unstable fuzz tests (#157, #158).
- [x] **orjson 3.13.0 advisories** accepted for test and CI locks only, until
  2027-03-12 (#156).

## 0.17.0 – Gold and Platinum (planned for February 2027)

Minimum release tier: **Gold**. Milestone [0.17.0](https://github.com/UMMgl/ha-arpav-meteo-idro/milestone/3).

- [x] **Reconfiguration flow** for the weather and hydrometric entries
  ([#6](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/6)): a weather entry can change municipality, zone
  or station and keeps its entity IDs, and a weather station can belong to one entry
  only; a hydrometric entry can change river (its stations stay in the options).
  Scope confirmed by the maintainer on 2026-11-30.
- [x] **Repair issues** ([#6](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/6)): a hydrometric station
  silent for 72 hours or gone from the ARPAV registry, with a fix flow that removes
  it from the entry; a weather station that stops publishing.
- [ ] **Rainfall context** over several time windows
  ([#47](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/47)): correct accumulation with strict completeness, provenance
  of each value, `measurement` state class for the windows, documentation and
  notification examples (decided by the maintainer on 2026-12-05). A 48-hour window,
  disabled by default, only if the data depth is confirmed; 72 hours deferred.
- [ ] **Re-evaluate ClusterFuzzLite** (fuzzing is currently covered by property
  tests of the XML parser only; [#118](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/118)).
- [ ] First quarterly review of the evidence register, February 2027 ([#119](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/119)).
- [x] Raise `release_tier` to `gold` once reconfiguration and repair issues are
  merged ([#127](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/127)).

## 0.17.x – Platinum typing

Milestone [0.17.x](https://github.com/UMMgl/ha-arpav-meteo-idro/milestone/6). Decided on 2026-11-30: strict typing does not
hold back the Gold release.

- [ ] **Strict typing (`mypy --strict`) for the whole integration**, Platinum
  ([#7](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/7)).
- [ ] **Example dashboards, from the 0.16.5 UX check:** raise the width at which the
  river charts sit side by side (about 1200 px), so short names are not cut below it;
  the empty space under the Recorder cards; the narrow wind view on wide screens.
  Each one checked on Home Assistant before the generator changes.
- [ ] **pip-audit accepted findings:** test the gate logic itself (expiry, version
  match), cap the expiry at one quarter, reject hidden entries, and drop an entry
  once a fixed version exists.

## Research backlog

Explorations with no release attached; each needs a design decision before any
implementation:
[#46](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/46),
[#48](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/48),
[#49](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/49),
[#50](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/50),
[#51](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/51),
[#52](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/52),
[#61](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/61),
[#72](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/72).

## Compliance

This is a non-commercial open source project. Regulation (EU) 2024/2847 (Cyber
Resilience Act) is handled as **due diligence**, not as a claim of conformity: the
project does not carry the CE marking, does not issue a declaration of
conformity and does not promise five years of support.

- [x] Scope decision, evidence register and review triggers
  ([#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28),
  [#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18), 0.16.0, PR [#58](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/58)).
- [x] Security gate on every release: scanning on the tagged commit, SBOM, release
  checksums and build provenance (0.16.0, PR [#65](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/65); evidence in
  [docs/security/evidence.md](docs/security/evidence.md)).
- [ ] Vulnerability handling: acknowledgement within 7 days and triage within
  2 weeks, as targets rather than guarantees; tabletop exercise in 0.16.1,
  negative gate proof in 0.16.4 ([#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18)).

## Upstream

Deferred in [#13](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/13). ARPAV Meteo e Idro is the active Home Assistant integration. ARPAV River Level provides a technical reference for hydrometric data quality and polling resilience.

- [ ] Propose the hydrometric part to davidecavestro/arpa-veneto-weather as a pull
  request (without the fork rename; contribution under BSD-3-Clause like the
  original project), if the author is interested.
