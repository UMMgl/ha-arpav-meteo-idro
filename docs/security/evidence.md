<!-- SPDX-License-Identifier: Apache-2.0 -->
# Security evidence register

One register for the OpenSSF Best Practices *passing* criteria and the OWASP
SAMM baseline ([#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28),
shared with [#21](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/21) and
[#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18)).

This register is evidence, not a certification: a badge or a self-assessment
is a declaration, the links below are what can be checked. Nothing here claims
conformity with the Cyber Resilience Act (see [cra-scope.md](cra-scope.md)).

## How to read it

* **Evidence** is a link to a file, a test, a merged pull request, a workflow
  run or a release asset. Relative links point to the repository at the
  commit you are reading; `main` runs and releases are pinned by URL.
* **Owner** is the person accountable for the control. The project has one
  maintainer, `@UMMgl`; AI agents prepare changes through their own GitHub App
  identity and never approve or merge (see
  [CONTRIBUTING.md](../../CONTRIBUTING.md)).
* **Reviewed** is the date the row was last checked against its evidence.
* **Gap / due** is empty when the evidence covers the criterion. Due dates were
  confirmed by the maintainer on 2026-11-16.
* Review cadence: after relevant changes (permissions, pipelines, critical
  dependencies, vulnerability handling) and quarterly, limited to changed
  rows and open gaps. First fixed review: **2027-02-16**.

Reviewed on **2026-11-16** against `main` (merge of
[#39](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/39)).
Sections 2, 3 and 4, and the rows that point to the risk assessment, were updated on
**2026-11-21** against `main` at `e545e35` (release 0.16.0 and the risk assessment); the
rows of section 1 that are not linked to the risk assessment keep their 2026-11-16
review date until the quarterly review.

## Reference runs and releases

| Short name | Link |
|---|---|
| `main` Security run | [run 43775005671](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005671) (gitleaks, bandit, pip-audit, zizmor, CodeQL) |
| `main` Tests run | [run 43775005676](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005676) |
| `main` Lint run | [run 43775005621](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005621) |
| `main` Validate run | [run 43775005780](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005780) (hassfest, HACS) |
| `main` Scorecard run | [run 43775005629](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005629) |
| Release 0.16.4 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.4), [Release run 47697507527](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/47697507527) on tag `0.16.4` (commit `e559c34`, `e559c3460ff7919b58f753314f5ca504b6d94579`); all jobs succeeded – *Release security gate*, *Release quality* (Pytest and the quality tier ratchet), *Release changelog* and *Release* (the *Release gate dry-run* job is skipped on a tag, as designed) – before publication; assets verified after publication: `SHA256SUMS` match the downloaded files, `manifest.json` in the ZIP has version 0.16.4, the [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.4/ha-arpav-meteo-idro.cdx.json) is CycloneDX 1.6 with version 0.16.4, and the build provenance attestation verifies against the [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.4/ha-arpav-meteo-idro.intoto.jsonl), signed by `release.yml` at `refs/tags/0.16.4`; the tag was created by the maintainer, as the tag ruleset requires; published 2026-12-06 |
| Release 0.16.5 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.5), [Release run 49091009358](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/49091009358) on tag `0.16.5` (commit `578edad`, `578edad43bee45cf0dd07d05b892b9d4e262d472`); all jobs succeeded – *Release security gate*, *Release quality* (Pytest and the quality tier ratchet), *Release changelog* and *Release* (the *Release gate dry-run* job is skipped on a tag, as designed) – before publication; assets verified after publication: `SHA256SUMS` match the downloaded files, `manifest.json` in the ZIP has version 0.16.5, the [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.5/ha-arpav-meteo-idro.cdx.json) is CycloneDX 1.6 with version 0.16.5, and the build provenance attestation verifies against the [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.5/ha-arpav-meteo-idro.intoto.jsonl), signed by `release.yml` at `refs/tags/0.16.5`; the tag was created by the maintainer, as the tag ruleset requires; published 2026-12-13 |
| Release 0.16.3 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.3), [Release run 46495048915](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/46495048915) on tag `0.16.3` (commit `550a5a3`, `550a5a37374c61604f4549bb3377092e399bd37b`); all jobs succeeded – *Release security gate*, *Release quality* (Pytest and the quality tier ratchet), *Release changelog* and *Release* (the *Release gate dry-run* job is skipped on a tag, as designed) – before publication; assets verified after publication: `SHA256SUMS` match the downloaded files, `manifest.json` in the ZIP has version 0.16.3, the [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.3/ha-arpav-meteo-idro.cdx.json) is CycloneDX 1.6 with version 0.16.3, and the build provenance attestation verifies against the [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.3/ha-arpav-meteo-idro.intoto.jsonl); published 2026-11-30 |
| Release 0.16.2 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.2), [Release run 46293300792](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/46293300792) on tag `0.16.2` (commit `c55a989`, `c55a98969974a3e385cc25856471721bcbb24209`); all jobs succeeded – *Release security gate*, *Release quality* (Pytest and the quality tier ratchet), *Release changelog* and *Release* – before publication; assets verified after publication: `SHA256SUMS` match the downloaded files, `manifest.json` in the ZIP has version 0.16.2, the [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.2/ha-arpav-meteo-idro.cdx.json) is CycloneDX 1.6 with version 0.16.2, and the build provenance attestation verifies against the [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.2/ha-arpav-meteo-idro.intoto.jsonl); published 2026-11-29 |
| Release 0.16.1 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.1), [Release run 46124240908](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/46124240908) on tag `0.16.1` (commit `0a59916`, `0a59916b89f4b6a5edf76224ab9cb06dc57433b9`); all jobs succeeded – *Release security gate*, *Release quality* (Pytest and the quality tier ratchet), *Release changelog* and *Release* – before publication; assets verified after publication: `SHA256SUMS` match the downloaded files, `manifest.json` in the ZIP has version 0.16.1, the [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.1/ha-arpav-meteo-idro.cdx.json) is CycloneDX 1.6 with version 0.16.1, and the build provenance attestation verifies against the [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.1/ha-arpav-meteo-idro.intoto.jsonl); published 2026-11-28 |
| Release 0.16.0 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.16.0), [Release run 44845687536](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/44845687536) on tag `0.16.0` (commit `663fb0b`; jobs *Release security gate* – gitleaks, bandit and pip-audit, zizmor, CodeQL for python and actions – and *Release quality tier* – Silver ratchet and per-module coverage – all passed before *Release* published); assets: ZIP, [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/ha-arpav-meteo-idro.cdx.json), [SHA256SUMS](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/SHA256SUMS), [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/ha-arpav-meteo-idro.intoto.jsonl); published 2026-11-21 |
| Release 0.15.5 | [release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.15.5), [Release run 43774490878](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43774490878); assets: ZIP, [SBOM](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.15.5/ha-arpav-meteo-idro.cdx.json), [SHA256SUMS](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.15.5/SHA256SUMS), [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.15.5/ha-arpav-meteo-idro.intoto.jsonl) |

Overall declaration (not proof by itself):
[OpenSSF Best Practices, project 16742](https://www.bestpractices.dev/en/projects/16742),
*passing* earned on 2026-11-15; the README carries the badge.

## 1. OpenSSF Best Practices – passing criteria

Answers follow the draft kept by the maintainer (`OPENSSF_BESTPRACTICES_PASSING.md`,
outside the repository) after the two documentation gaps were closed by
[#40](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/40). *Met* = evidence
exists; *N/A* = not applicable with the reason given.

### Basics

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| description_good | Met | [README.md](../../README.md) (introduction) | @UMMgl | 2026-11-16 | |
| interact | Met | [Issues](https://github.com/UMMgl/ha-arpav-meteo-idro/issues), [CONTRIBUTING.md](../../CONTRIBUTING.md), [SECURITY.md](../../SECURITY.md) | @UMMgl | 2026-11-16 | |
| contribution | Met | [CONTRIBUTING.md](../../CONTRIBUTING.md) ("GitHub is used for everything") | @UMMgl | 2026-11-16 | |
| contribution_requirements | Met | [CONTRIBUTING.md](../../CONTRIBUTING.md) ("Requirements for acceptable contributions", licensing); closed by [#40](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/40) | @UMMgl | 2026-11-16 | |
| floss_license | Met | [LICENSE](../../LICENSE) (Apache-2.0), [LICENSE-BSD-3-Clause](../../LICENSE-BSD-3-Clause), [NOTICE](../../NOTICE) | @UMMgl | 2026-11-16 | |
| floss_license_osi | Met | Apache-2.0 and BSD-3-Clause are both OSI-approved (SPDX expression in [pyproject.toml](../../pyproject.toml)) | @UMMgl | 2026-11-16 | |
| license_location | Met | [LICENSE](../../LICENSE), [LICENSE-BSD-3-Clause](../../LICENSE-BSD-3-Clause) at the repository root; both also inside the release ZIP ([release.yml](../../.github/workflows/release.yml)) | @UMMgl | 2026-11-16 | |
| documentation_basics | Met | [README.md](../../README.md) (installation, configuration, troubleshooting) | @UMMgl | 2026-11-16 | |
| documentation_interface | Met | [README.md](../../README.md) (entities, attributes, actions), [services.yaml](../../custom_components/arpav_meteo_idro/services.yaml) | @UMMgl | 2026-11-16 | |
| sites_https | Met | Repository, issues and releases are served by GitHub over HTTPS | @UMMgl | 2026-11-16 | |
| discussion | Met | [Issues](https://github.com/UMMgl/ha-arpav-meteo-idro/issues) and [pull requests](https://github.com/UMMgl/ha-arpav-meteo-idro/pulls) | @UMMgl | 2026-11-16 | |
| english | Met | Documentation, issues and code are in English (Italian UI translation in [it.json](../../custom_components/arpav_meteo_idro/translations/it.json)) | @UMMgl | 2026-11-16 | |
| maintained | Met | [Releases](https://github.com/UMMgl/ha-arpav-meteo-idro/releases) 0.15.0–0.15.5 in November 2026 | @UMMgl | 2026-11-16 | Single maintainer, no continuity plan; revisit at each quarterly review |

### Change control

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| repo_public | Met | <https://github.com/UMMgl/ha-arpav-meteo-idro> | @UMMgl | 2026-11-16 | |
| repo_track | Met | Git history; changes reach `main` through [merged pull requests](https://github.com/UMMgl/ha-arpav-meteo-idro/pulls?q=is%3Apr+is%3Amerged) | @UMMgl | 2026-11-16 | Branch protection settings are not readable by the App token; confirmed by the maintainer on 2026-11-16 and again on 2026-11-21 (a statement, not a screenshot); next check 2027-02-16; the repository has no rulesets (API `rules/branches/main` returned an empty list) |
| repo_interim | Met | Work happens on branches and pull requests before merge (e.g. [#39](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/39)) | @UMMgl | 2026-11-16 | |
| repo_distributed | Met | Git | @UMMgl | 2026-11-16 | |
| version_unique | Met | Unique tags 0.15.0–0.15.5 ([releases](https://github.com/UMMgl/ha-arpav-meteo-idro/releases)); the manifest version is set from the tag in [release.yml](../../.github/workflows/release.yml) | @UMMgl | 2026-11-16 | |
| version_semver | Met | MAJOR.MINOR.PATCH tags, `b`/`rc` pre-release suffixes ([SECURITY.md](../../SECURITY.md), "Verifying a release") | @UMMgl | 2026-11-16 | |
| version_tags | Met | One git tag per release | @UMMgl | 2026-11-16 | |
| release_notes | Met | GitHub release notes generated per tag ([release.yml](../../.github/workflows/release.yml), changelog step); [CHANGELOG.md](../../CHANGELOG.md) | @UMMgl | 2026-11-16 | |
| release_notes_vulns | Met (no applicable case) | No publicly known runtime vulnerability has been fixed in a release. The 0.15.4 hardening ([#22](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/22), [#16](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/16)) is described in the pull requests but is not a security entry in the [0.15.4 notes](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/tag/0.15.4) | @UMMgl | 2026-11-16 | Add a "Security" section to the release notes when a vulnerability is fixed; due: first such release |

### Reporting

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| report_process | Met | [CONTRIBUTING.md](../../CONTRIBUTING.md) ("Report bugs"), [issue template](../../.github/ISSUE_TEMPLATE/bug_report.md) | @UMMgl | 2026-11-16 | |
| report_tracker | Met | [GitHub issues](https://github.com/UMMgl/ha-arpav-meteo-idro/issues) | @UMMgl | 2026-11-16 | |
| report_responses | Met | Issues answered by the maintainer in [the public history](https://github.com/UMMgl/ha-arpav-meteo-idro/issues?q=is%3Aissue) | @UMMgl | 2026-11-16 | |
| enhancement_responses | Met | Enhancements are triaged in [ROADMAP.md](../../ROADMAP.md) and issues | @UMMgl | 2026-11-16 | |
| report_archive | Met | Issues are public and searchable | @UMMgl | 2026-11-16 | |
| vulnerability_report_process | Met | [SECURITY.md](../../SECURITY.md) ("Reporting a vulnerability") | @UMMgl | 2026-11-16 | |
| vulnerability_report_private | Met | GitHub private vulnerability reporting, enabled (repository API `private-vulnerability-reporting` returned `enabled: true` on 2026-11-16); link in [SECURITY.md](../../SECURITY.md) | @UMMgl | 2026-11-16 | |
| vulnerability_report_response | Met | Targets in [SECURITY.md](../../SECURITY.md) ("Response targets"): acknowledgement within 7 days, triage within 2 weeks; no report received so far | @UMMgl | 2026-11-16 | Targets are internal, not SLAs; there is no backup contact (decided by the maintainer on 2026-11-21, G9 in [risk-assessment.md](risk-assessment.md), stated in [SECURITY.md](../../SECURITY.md)); exercised on paper on 2026-11-21 ([exercise](exercises/2026-11-vulnerability-report.md)) |

### Quality

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| build | N/A | Python integration without a build step; the release workflow only packages the ZIP ([release.yml](../../.github/workflows/release.yml)) | @UMMgl | 2026-11-16 | |
| build_common_tools | Met | GitHub Actions, pip | @UMMgl | 2026-11-16 | |
| build_floss_tools | Met | Python, pip, pytest, Ruff (all FLOSS) | @UMMgl | 2026-11-16 | |
| test | Met | [tests/](../../tests), [Tests run on `main`](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005676) | @UMMgl | 2026-11-16 | |
| test_invocation | Met | `python -m pytest tests` in [CONTRIBUTING.md](../../CONTRIBUTING.md) and [tests.yml](../../.github/workflows/tests.yml) | @UMMgl | 2026-11-16 | |
| test_most | Met | Coverage measured in CI with a floor (`fail_under` in [pyproject.toml](../../pyproject.toml), [#55](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/55)) | @UMMgl | 2026-11-16 | Floor is 70 %; target above 95 % tracked in [#5](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/5) |
| test_continuous_integration | Met | [tests.yml](../../.github/workflows/tests.yml) on every pull request and push to `main` | @UMMgl | 2026-11-16 | |
| test_policy | Met | [CONTRIBUTING.md](../../CONTRIBUTING.md) ("Tests"); [#40](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/40) | @UMMgl | 2026-11-16 | |
| tests_are_added | Met | Recent pull requests add tests, e.g. [#34](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/34), [#35](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/35), [#37](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/37) | @UMMgl | 2026-11-16 | |
| tests_documented_added | Met | [CONTRIBUTING.md](../../CONTRIBUTING.md) ("Tests") | @UMMgl | 2026-11-16 | |
| warnings | Met | Ruff ([lint.yml](../../.github/workflows/lint.yml), [.ruff.toml](../../.ruff.toml)), bandit and zizmor ([security.yml](../../.github/workflows/security.yml)) | @UMMgl | 2026-11-16 | |
| warnings_fixed | Met | Checks green on `main`: [Security](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005671), [Lint](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005621) | @UMMgl | 2026-11-16 | |
| warnings_strict | Met | Findings fail the checks; the required checks are listed in [CONTRIBUTING.md](../../CONTRIBUTING.md) | @UMMgl | 2026-11-16 | Required-check settings are confirmed by the maintainer only |

### Security

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| know_secure_design | Met | OWASP review in [#21](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/21); `defusedxml` and size limit in [hydro.py](../../custom_components/arpav_meteo_idro/hydro.py); least-privilege `permissions:` in the [workflows](../../.github/workflows) | @UMMgl | 2026-11-16 | |
| know_common_errors | Met | Same; fuzzing of the parser ([test_hydro_fuzz.py](../../tests/test_hydro_fuzz.py)) | @UMMgl | 2026-11-16 | |
| crypto_published, crypto_call, crypto_floss, crypto_keylength, crypto_working, crypto_weaknesses, crypto_pfs, crypto_password_storage, crypto_random | N/A | The integration implements no cryptography and stores no passwords; HTTPS is handled by Home Assistant's aiohttp session | @UMMgl | 2026-11-16 | |
| delivery_mitm | Met | Releases over HTTPS from GitHub; [SHA256SUMS](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.15.5/SHA256SUMS) and [attestation bundle](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.15.5/ha-arpav-meteo-idro.intoto.jsonl) | @UMMgl | 2026-11-16 | |
| delivery_unsigned | Met | No hash is fetched over plain HTTP; verification steps in [SECURITY.md](../../SECURITY.md) ("Verifying a release") | @UMMgl | 2026-11-16 | |
| vulnerabilities_fixed_60_days | Met | pip-audit on every requirements file in every CI run and weekly ([security.yml](../../.github/workflows/security.yml), [`main` run](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005671)); the only accepted findings, in the test and development requirements, are those of orjson 3.13.0 and Pillow 13.0.0, which have no fixed version, until 2027-03-12 ([SECURITY.md](../../SECURITY.md)) | @UMMgl | 2026-11-16 |  |
| vulnerabilities_critical_fixed | Met | Same | @UMMgl | 2026-11-16 | |
| no_leaked_credentials | Met | The integration needs no credentials; gitleaks over the full history ([security.yml](../../.github/workflows/security.yml), `secrets` job) | @UMMgl | 2026-11-16 | GitHub secret scanning with push protection is enabled per the maintainer; the setting is not readable by the App token |

### Analysis

| Criterion | Status | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| static_analysis | Met | CodeQL (Python, Actions), bandit, Ruff: [security.yml](../../.github/workflows/security.yml), [lint.yml](../../.github/workflows/lint.yml) | @UMMgl | 2026-11-16 | |
| static_analysis_common_vulnerabilities | Met | CodeQL `security-extended` queries, bandit | @UMMgl | 2026-11-16 | |
| static_analysis_fixed | Met | Required checks must pass before merge | @UMMgl | 2026-11-16 | |
| static_analysis_often | Met | Every pull request, every push to `main`, weekly schedule | @UMMgl | 2026-11-16 | |
| dynamic_analysis | Met | Hypothesis property-based fuzzing of the XML parser: [test_hydro_fuzz.py](../../tests/test_hydro_fuzz.py), [#34](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/34) | @UMMgl | 2026-11-16 | Continuous fuzzing (Scorecard *Fuzzing*) not adopted; see [#29](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/29) |
| dynamic_analysis_unsafe | N/A | Python is memory-safe | @UMMgl | 2026-11-16 | |
| dynamic_analysis_enable_assertions | Met | pytest runs with assertions enabled | @UMMgl | 2026-11-16 | |
| dynamic_analysis_fixed | Met | The fuzzing found one parser bug (`parse_instant`), fixed in [#34](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/34) ([CHANGELOG.md](../../CHANGELOG.md)) | @UMMgl | 2026-11-16 | |

## 2. OWASP SAMM v2 – level 1 baseline

**Status: validated by the maintainer on 2026-11-21.** The baseline was
prepared by an AI agent from repository evidence (first draft 2026-11-16,
updated 2026-11-21) and validated activity by activity by the maintainer on
2026-11-21. First review: **2027-02-16**. The ratings are the project's own
self-assessment of this repository, its CI and its releases; they are not a
certification or the result of an external SAMM assessment.

Scale used: **Yes** = the level-1 activity is in place and evidenced;
**Partial** = in place for part of the scope or not formalised; **No** = not
in place. Activity wording is the level-1 objective of each stream in the
[SAMM v2 model](https://owaspsamm.org/model/). Scope: this repository, its CI
and its releases (one maintainer, no organisation).

### Governance

| Practice – stream (level-1 activity) | Rating | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| Strategy & Metrics – Create and Promote (identify organisational drivers related to risk tolerance) | Yes | Risk tolerance in section 1 of [risk-assessment.md](risk-assessment.md); drivers recorded in [#18](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/18) (scope decision 2026-11-15) and [cra-scope.md](cra-scope.md) | @UMMgl | 2026-11-21 |  |
| Strategy & Metrics – Measure and Improve (define metrics) | Partial | Indicators defined in [#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28) (releases with complete evidence, expired exceptions); Scorecard runs weekly ([run](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005629)) | @UMMgl | 2026-11-21 | Metrics are defined but not yet collected; first values at the 2027-02-16 review |
| Policy & Compliance – Policy and Standards (security baseline of policies and standards) | Yes | [SECURITY.md](../../SECURITY.md), [CONTRIBUTING.md](../../CONTRIBUTING.md) (requirements for contributions), [quality_scale.yaml](../../custom_components/arpav_meteo_idro/quality_scale.yaml) | @UMMgl | 2026-11-21 |  |
| Policy & Compliance – Compliance Management (identify third-party compliance drivers) | Yes | [cra-scope.md](cra-scope.md) (CRA), data licence in [README.md](../../README.md) ("Data provenance", CC BY 4.0), [NOTICE](../../NOTICE) | @UMMgl | 2026-11-21 |  |
| Education & Guidance – Training and Awareness (security awareness training for developers) | Yes | The maintainer has security training (maintainer statement, 2026-11-21) | @UMMgl | 2026-11-21 |  |
| Education & Guidance – Organization and Culture (security champion in each team) | Yes | Single-maintainer project: the maintainer is the security contact ([SECURITY.md](../../SECURITY.md)); confirmed by the maintainer on 2026-11-21 | @UMMgl | 2026-11-21 |  |

### Design

| Practice – stream (level-1 activity) | Rating | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| Threat Assessment – Application Risk Profile (basic assessment of likelihood and impact) | Yes | Risks R1-R13 with cause, controls and residual risk in [risk-assessment.md](risk-assessment.md) (section 5); summary in [SECURITY.md](../../SECURITY.md) ("What the integration does") | @UMMgl | 2026-11-21 |  |
| Threat Assessment – Threat Modeling (best-effort, risk-based modelling) | Yes | Assets, trust boundaries B1-B6 and the risks of each input in [risk-assessment.md](risk-assessment.md) (sections 2, 3 and 5): a reasoned list, not a formal model, which is what level 1 asks for | @UMMgl | 2026-11-21 |  |
| Security Requirements – Software Requirements (security objectives mapped to functional requirements) | Yes | [security-requirements.md](security-requirements.md): 17 numbered requirements, each with its implementation, its test or workflow and its status; open requirements are linked to gaps G1, G2 and G6 (G1 closed on 2026-11-26, G2 on 2026-11-28) | @UMMgl | 2026-11-21 | Three requirements were open (SR-3, SR-8 and the negative proof of SR-14), tracked as G1, G2 and G6; SR-3 (G1) closed on 2026-11-26 and SR-8 (G2) on 2026-11-28; only the negative proof of SR-14 (G6) is open |
| Security Requirements – Supplier Security (evaluate the supplier) | Yes | Suppliers evaluated in [risk-assessment.md](risk-assessment.md) (section 6): ARPAV, aviationweather.gov, `defusedxml`, Home Assistant and HACS, GitHub, the upstream project; data licence in [README.md](../../README.md) ("Data provenance") | @UMMgl | 2026-11-21 |  |
| Secure Architecture – Architecture Design (basic security principles during design) | Yes | [design-principles.md](design-principles.md): nine principles, each linked to the code or the workflow where it shows | @UMMgl | 2026-11-21 | Two principles are not fully met yet: the download size limit (G1) and the weather and METAR back-off (G2, closed on 2026-11-28) |
| Secure Architecture – Technology Management (elicit technologies and integrations to identify risk) | Yes | [SBOM of every release](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/ha-arpav-meteo-idro.cdx.json); hashed tool requirements (`requirements_*.txt`); [diagnostics.py](../../custom_components/arpav_meteo_idro/diagnostics.py) redacts location data | @UMMgl | 2026-11-21 |  |

### Implementation

| Practice – stream (level-1 activity) | Rating | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| Secure Build – Build Process (formal, repeatable build) | Yes | [release.yml](../../.github/workflows/release.yml), actions pinned to full commit SHAs, tools and test requirements installed with `--require-hashes` ([requirements_test.txt](../../requirements_test.txt), [tests.yml](../../.github/workflows/tests.yml)); [Release run 44845687536](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/44845687536) | @UMMgl | 2026-11-21 |  |
| Secure Build – Software Dependencies (BOM of applications, opportunistic analysis) | Yes | [SBOM (CycloneDX)](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/ha-arpav-meteo-idro.cdx.json) in every release since 0.15.4; pip-audit and Dependabot ([dependabot.yml](../../.github/dependabot.yml)); no waivers | @UMMgl | 2026-11-21 |  |
| Secure Deployment – Deployment Process (formalise the deployment, secure tooling) | Yes | Tag-triggered [release.yml](../../.github/workflows/release.yml) with the security gate on the tagged commit and the quality ratchet before publishing; [Release run 44845687536](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/44845687536); [SHA256SUMS](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/SHA256SUMS) and [attestation](https://github.com/UMMgl/ha-arpav-meteo-idro/releases/download/0.16.0/ha-arpav-meteo-idro.intoto.jsonl) | @UMMgl | 2026-11-21 | The gate was shown blocking a release on 2026-12-05: [Release run 47548898287](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/47548898287) (G6 in [risk-assessment.md](risk-assessment.md), closed; no tag needed) |
| Secure Deployment – Secret Management (limit access to production secrets) | Yes | The project has no runtime secrets; release uses the workflow `GITHUB_TOKEN` and OIDC with narrow `permissions:`. One private key per GitHub App, kept in a single protected private store (multi-factor authentication, single user), never in the repository or in CI secrets; handling, rotation and revocation in [risk-assessment.md](risk-assessment.md) ("App credentials") | @UMMgl | 2026-11-21 | First key rotation due 2027-11 (G7) |
| Defect Management – Defect Tracking (structured tracking of security defects) | Yes | GitHub issues, code scanning alerts, private vulnerability reports; response targets in [SECURITY.md](../../SECURITY.md) | @UMMgl | 2026-11-21 |  |
| Defect Management – Metrics and Feedback (review recorded defects, derive quick wins) | Yes | Scorecard findings turned into issues #24–#27 ([#21](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/21)), all closed; gaps G1-G10 with due dates in [risk-assessment.md](risk-assessment.md) | @UMMgl | 2026-11-21 | Repeat at each quarterly review |

### Verification

| Practice – stream (level-1 activity) | Rating | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| Architecture Assessment – Architecture Validation (identify components, review basic security provisioning) | Yes | Component list in [README.md](../../README.md) and [hydro_topology.md](../hydro_topology.md); components, boundaries and controls reviewed in [risk-assessment.md](risk-assessment.md) | @UMMgl | 2026-11-21 |  |
| Architecture Assessment – Architecture Mitigation (ad-hoc review for unmitigated threats) | Yes | The risk assessment of 2026-11-21 produced the gaps G1-G10 with due dates ([risk-assessment.md](risk-assessment.md)); the earlier OWASP review in [#21](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/21) produced fixes ([#22](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/22)) | @UMMgl | 2026-11-21 | Repeat at the 2027-02-16 review, after the open gaps are worked |
| Requirements-driven Testing – Control Verification (test for software security controls) | Yes | Each requirement of [security-requirements.md](security-requirements.md) names its test or workflow: parser limits ([test_hydro.py](../../tests/test_hydro.py), [test_hydro_fuzz.py](../../tests/test_hydro_fuzz.py)), concurrency limit and back-off ([test_hydro_ha.py](../../tests/test_hydro_ha.py), [test_backoff.py](../../tests/test_backoff.py), [test_backoff_ha.py](../../tests/test_backoff_ha.py)), diagnostics ([test_gold_ha.py](../../tests/test_gold_ha.py)), weather and METAR error paths ([test_weather_flow_http.py](../../tests/test_weather_flow_http.py), [test_metar.py](../../tests/test_metar.py)); coverage floor in CI | @UMMgl | 2026-11-21 | No test asserts the timeout argument of each request (SR-6, checked by review); the download size limit (SR-3, G1) and the weather back-off (SR-8, G2) are implemented since 2026-11-26 and 2026-11-28 |
| Requirements-driven Testing – Misuse/Abuse Testing (security fuzz testing) | Yes | [test_hydro_fuzz.py](../../tests/test_hydro_fuzz.py), [#34](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/34) | @UMMgl | 2026-11-21 |  |
| Security Testing – Scalable Baseline (automated security testing tools) | Yes | [Security run on `main`](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/43775005671): CodeQL, bandit, pip-audit, gitleaks, zizmor; the same checks gate every release | @UMMgl | 2026-11-21 |  |
| Security Testing – Deep Understanding (manual testing of high-risk components) | No | None. A review of the parser by an agent is not manual testing by a person, so the paper review of 2026-11-21 does not count | @UMMgl | 2026-11-21 | Guided manual review of the parser (`hydro.py`) by the maintainer, planned for 0.17, or accepted as a No; decision at the 2027-02-16 review |

### Operations

| Practice – stream (level-1 activity) | Rating | Evidence | Owner | Reviewed | Gap / due |
|---|---|---|---|---|---|
| Incident Management – Incident Detection (best-effort detection from log data) | Partial | Code scanning and Dependabot alerts; the integration logs failed requests ([hydro_coordinator.py](../../custom_components/arpav_meteo_idro/hydro_coordinator.py)); Home Assistant owns the runtime logs | @UMMgl | 2026-11-21 | No detection in the installations of the users (outside the project's control); accepted |
| Incident Management – Incident Response (roles and responsibilities) | Partial | Maintainer is the single contact ([SECURITY.md](../../SECURITY.md)); acknowledgement 7 days, triage 2 weeks as internal targets; tabletop exercise done on 2026-11-21: [exercise](exercises/2026-11-vulnerability-report.md) | @UMMgl | 2026-11-21 | No backup contact: decided by the maintainer on 2026-11-21 (G9 closed), residual risk R12 stays in [risk-assessment.md](risk-assessment.md); Partial by choice |
| Environment Management – Configuration Hardening (best-effort hardening) | Yes | Workflows with least-privilege `permissions:` and zizmor ([security.yml](../../.github/workflows/security.yml)); secret scanning with push protection, branch protection and two-factor authentication confirmed by the maintainer on 2026-11-21 (a statement: the settings are not readable by the App token) | @UMMgl | 2026-11-21 | Settings re-confirmed at the 2027-02-16 review (G10) |
| Environment Management – Patching and Updating (best-effort patching) | Yes | [dependabot.yml](../../.github/dependabot.yml), weekly pip-audit, lock refresh procedure in [SECURITY.md](../../SECURITY.md) | @UMMgl | 2026-11-21 |  |
| Operational Management – Data Protection (basic data protection practices) | Yes | No personal data processed; diagnostics redact coordinates ([diagnostics.py](../../custom_components/arpav_meteo_idro/diagnostics.py)); [SECURITY.md](../../SECURITY.md) ("What the integration does") | @UMMgl | 2026-11-21 |  |
| Operational Management – System Decommissioning / Legacy Management (decommission unused services; manage upgrades individually) | Yes | [SECURITY.md](../../SECURITY.md) ("Supported versions"): only the latest release is supported, fixes are not backported, update through HACS; removals are announced a release ahead (the manual station order, [#38](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/38)) | @UMMgl | 2026-11-21 |  |

Summary of the validated ratings (30 level-1 activities): **26 Yes, 3 Partial,
1 No** (draft of 2026-11-16: 13 Yes, 14 Partial, 3 No).

Open points of the baseline:

* *Measure and Improve* (Partial): metrics are defined but not collected; first
  values at the 2027-02-16 review.
* *Incident Detection* (Partial): no visibility on the users' installations;
  outside the project's control, accepted.
* *Incident Response* (Partial): no backup contact; a deliberate choice of the
  maintainer (2026-11-21).
* *Deep Understanding* (No): guided manual review of the parser planned for
  0.17, or accepted as a No.
* No requirement is open behind the Yes ratings: the negative proof of the
  release gate (SR-14, G6) was shown on 2026-12-05; SR-3 (G1) was closed on
  2026-11-26 and SR-8 (G2) on 2026-11-28 (pull request [#95](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/95), merge `f3d29e7`).

## 3. Risk assessment and exercises

| Item | Evidence | Owner | Reviewed | Next review | Open gaps |
|---|---|---|---|---|---|
| Risk assessment (assets, trust boundaries, risks R1-R13, controls C1-C20, suppliers) | [risk-assessment.md](risk-assessment.md), links checked against `main` at `18740e3` | @UMMgl | 2026-11-21 (draft by an AI agent, to be validated by the maintainer) | 2027-02-16 | G3, G5 and G6 with proposed due dates (G1 closed on 2026-11-26 by pull request [#83](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/83); G2 closed on 2026-11-28 by pull request [#95](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/95); G4 closed: the concurrency test exists); G7 documented (rotation 2027-11); G8, G9, G10 closed by the maintainer's statements of 2026-11-21 |
| Tabletop exercise of vulnerability handling (scenario: oversized response, paper only) | [exercises/2026-11-vulnerability-report.md](exercises/2026-11-vulnerability-report.md) | @UMMgl | 2026-11-21 | Yearly (2027-11), after the first real report, or after a process change | F6 (checks on private forks), F7 (Security section in release notes, gate never seen failing) |
| OWASP mapping (Top 10 2021, CI/CD Top 10, ASVS 5.0 level 1, required checks on `main`) | [owasp-mapping.md](owasp-mapping.md), written against `main` at `13bd977`; G2 / SR-8 rows updated in pull request [#100](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/100) against `main` at `f3d29e7` (the merge of #95), redirect rows (A10, SR-18) updated in the same pull request against `main` at `16a2220` (the merge of #107); the required-checks list is the maintainer's session's report, not verified by the App | @UMMgl | 2026-11-26 (draft by an AI agent, to be validated by the maintainer) | 2027-02-16 | G6, see its section 5 (G2 closed on 2026-11-28, redirect restriction closed on 2026-11-30) |

## 4. Gaps linked to other work

| Gap | Where it is tracked | Target |
|---|---|---|
| Security checks as release gate on the tagged SHA | Done: [release.yml](../../.github/workflows/release.yml), [Release run 44845687536](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/44845687536); negative test (G6, closed): [Release run 47548898287](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/47548898287) failed the gate and published nothing, [control run 47546662560](https://github.com/UMMgl/ha-arpav-meteo-idro/actions/runs/47546662560) | Done on 2026-12-05 |
| Hash-pinned test requirements (Scorecard alerts #2, #3, #8) | Done: `requirements_test.txt` is compiled with hashes and installed with `--require-hashes` ([tests.yml](../../.github/workflows/tests.yml)) | |
| Weather part on the Home Assistant session | Done in 0.16.0 ([CHANGELOG.md](../../CHANGELOG.md)); back-off and concurrency limit for the weather and METAR parts: done on 2026-11-28 (G2, [#95](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/95), merge `f3d29e7`) | |
| Download size limit for XML and JSON responses | Done on 2026-11-26: [http_limits.py](../../custom_components/arpav_meteo_idro/http_limits.py), pull request [#83](https://github.com/UMMgl/ha-arpav-meteo-idro/pull/83) (G1 in [risk-assessment.md](risk-assessment.md), SR-3 in [security-requirements.md](security-requirements.md)) | |
| Risk analysis, threat list, simulated vulnerability report | Done (drafts) on 2026-11-21: section 3 above | |
| Security requirements and design principles | Done on 2026-11-21: [security-requirements.md](security-requirements.md), [design-principles.md](design-principles.md); SR-14 negative proof (G6) closed on 2026-12-05; SR-3 (G1) closed on 2026-11-26, SR-8 (G2) on 2026-11-28 | See the gaps |
| Backup contact | Closed: none, decided by the maintainer on 2026-11-21 (G9); residual risk R12 | Quarterly review |
| SAMM baseline validation | Done: validated by the maintainer on 2026-11-21 (section 2 above); tracked in [#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28) | |
| First dated review of the register | [#28](https://github.com/UMMgl/ha-arpav-meteo-idro/issues/28) | 2027-02-16 |
