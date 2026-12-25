# Security policy

## Supported versions

Only the latest release of ARPAV Meteo e Idro receives fixes. No support
period is promised: this is a volunteer project and fixes are made on a
best-effort basis. In practice, fixes are never backported: a user of an older
release is asked to update to the latest one through HACS (it may include other
changes, see the [changelog](CHANGELOG.md)).

## Scope and the Cyber Resilience Act

ARPAV Meteo e Idro is free and open-source software, developed and distributed
by a private maintainer without monetisation, and no commercialisation is
planned (maintainer decision of 2026-11-15). The project therefore treats
itself as outside the commercial scope of the EU Cyber Resilience Act
(Regulation (EU) 2024/2847) and pursues its security practices voluntarily, as
proportionate due diligence. It does not claim conformity with the Act, carries
no CE marking, issues no declaration of conformity and makes no support-period
commitment.

The scope is reviewed if paid support, a sale, an organisation supporting the
project for commercial use or integration into a commercial product appears.
The assessment, its factual basis, the reassessment triggers and the treatment
of each requirement are in [docs/security/cra-scope.md](docs/security/cra-scope.md);
the evidence for the security practices is in
[docs/security/evidence.md](docs/security/evidence.md), the risk analysis with
its open gaps in [docs/security/risk-assessment.md](docs/security/risk-assessment.md),
the security objectives as testable requirements in
[docs/security/security-requirements.md](docs/security/security-requirements.md),
the design principles in
[docs/security/design-principles.md](docs/security/design-principles.md),
the mapping of these controls to the OWASP Top 10, the OWASP Top 10 CI/CD
Security Risks and ASVS 5.0 level 1 in
[docs/security/owasp-mapping.md](docs/security/owasp-mapping.md)
and the first paper exercise of the process below in
[docs/security/exercises/](docs/security/exercises/2026-11-vulnerability-report.md).

## Reporting a vulnerability

Please report vulnerabilities privately through
[GitHub private vulnerability reporting](https://github.com/UMMgl/ha-arpav-meteo-idro/security/advisories/new),
not in public issues. Include the version, what you observed and how to
reproduce it. A report that reaches the project in another way (a public
issue, a comment) is moved to private reporting, and the public text is removed
or reduced on request.

### What to expect

* The project has a single maintainer and no backup contact: a report waits for
  the maintainer, and the response targets below may not be met when the
  maintainer is unavailable.
* The report is read by the maintainer only, and is not shared with anyone else.
  Unpublished details and proofs of concept are not given to AI tools unless the
  maintainer decides so for that report.
* You get an acknowledgement, then the outcome of the triage: whether it is a
  vulnerability, which versions are affected, how severe it is, and whether and
  how it will be fixed.
* No fixing time and no embargo length are promised. You are told the planned
  date of publication beforehand, and are credited if you wish.

### Response targets

These are internal targets of a volunteer project, not service-level
agreements, and they promise no fixing time:

* **acknowledgement** of a report within **7 days**;
* **triage** (is it a vulnerability, how severe, which versions) within
  **2 weeks**;
* a vulnerability that is confirmed to be actively exploited is handled with
  immediate priority;
* when a vulnerability is confirmed, the fix is released in the latest release
  and announced with a GitHub Security Advisory, whatever its severity, unless
  it has no effect on users of a released version. HACS does not show advisories
  to users: the advisory and the release notes are the channels.

## What the integration does

* It only reads public ARPAV open data over HTTPS (no credentials, no personal
  data) and the public METAR service, using the Home Assistant web session.
* XML is parsed with `defusedxml` only (no entity expansion, no external
  resources); documents larger than 5 MB or HTML pages are rejected. Every
  response is read in chunks and the download is aborted as soon as it passes
  the limit (5 MiB for XML, 10 MiB for the JSON of the weather and METAR parts),
  so an oversized or endless body is never held in memory whole; an oversized
  response is handled like any failed request, and the 30 second timeout still
  bounds the time (see
  [docs/security/risk-assessment.md](docs/security/risk-assessment.md)).
* It writes only to the Home Assistant entity states and to the Recorder
  statistics of its own sensors.

## Checks in CI

Every pull request and every push to `main` runs: secret scanning of the whole
history (gitleaks), static analysis (bandit, CodeQL for Python and GitHub
Actions), known vulnerabilities of the runtime requirements (pip-audit), and
the Home Assistant validations (hassfest, HACS). Dependabot updates the
workflows and the Python requirements; GitHub secret scanning with push
protection is enabled on the repository.

## Pinned tools and dependency audit

The tools that the workflows install (bandit, pip-audit, zizmor, cyclonedx-bom,
Ruff and the other lint tools) come from `requirements_security.txt`,
`requirements_release.txt` and `requirements_ci.txt`: exact versions with
SHA-256 hashes for Linux and CPython 3.14, installed with `pip install
--require-hashes`. They are generated from the matching `.in` files:

```bash
uv pip compile --generate-hashes --python-version 3.14 --python-platform linux requirements_security.in -o requirements_security.txt
```

The lock files are refreshed by regenerating them with the command above (also
the first line of each file), for example when the weekly pip-audit run reports
a finding. Dependabot's pip ecosystem is enabled for the repository, but it is
not relied on for these files: it is not verified that it updates hashed
compiled files consistently, so review any Dependabot pull request that touches
them and regenerate the file with `uv` before merging.

`requirements_runtime.txt` is the exception: it is written by hand and is used only by the release workflow, to build the SBOM of the runtime requirement. It pins `defusedxml` with the version and hashes of `requirements_release.txt`; when `defusedxml` changes, copy both from there (`tests/test_requirements_runtime.py` fails if the file, the manifest and `requirements_release.txt` disagree).

pip-audit runs on every `requirements*.txt` file and on the `requirements` of
`manifest.json` in each CI run and every Monday; a finding fails the check and is
either fixed by upgrading or listed here with the reason. An accepted finding
states the package and version, whether it is shipped or only used by tests or
the build, why it cannot be exploited here or what compensates for it, and an
expiry date (at most one quarter); it is removed or renewed with a new reason at
the quarterly review.

Accepted findings, listed one per requirements file in
[`.github/pip-audit-accepted.txt`](.github/pip-audit-accepted.txt). The Security
workflow accepts an ID only for the file named in its entry, never for the
`manifest.json` requirements, and fails when an entry has expired, is malformed or
no longer matches a finding of that file (the package was upgraded or fixed).

- **orjson 3.13.0**: PYSEC-2026-4403 (`loads()` key hash collision), PYSEC-2026-4404
  and PYSEC-2026-4406 (`dumps()` heap buffer overflows), PYSEC-2026-4405 (`loads()`
  of a released `memoryview`). No fixed version exists, and Home Assistant
  2026.12.0 requires `orjson==3.13.0`. Accepted in `requirements_test.txt` (the
  test lock, installed by the Tests workflow) and `requirements_ha.txt` (the Home
  Assistant release the integration is developed against: audited, not installed by
  any workflow). Not shipped: the integration's only requirement is `defusedxml`;
  the orjson that runs in a user's Home Assistant is a dependency of Home Assistant
  itself and is fixed by Home Assistant updates. Not exploitable here: the
  advisories need JSON or Python data controlled by an attacker, while the tests
  read only the recorded documents in `tests/fixtures/` and objects built by the
  tests, never JSON from an external source. Compensating controls: the Tests job
  runs on a throw-away runner with `contents: read` and no secrets, and a change to
  the fixtures is reviewed like code; pip-audit runs on every change and every
  Monday. **Expires 2027-03-12.** Remove the entries (here and in the file) as soon
  as Home Assistant adopts a fixed orjson release and the locks move to it; the
  workflow fails once they no longer match.
- **Pillow 13.0.0**: CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, medium, published
  2026-12-22): an `ImageMath` integer division or modulo of `INT32_MIN` by `-1`
  crashes the process. No fixed version exists, and Home Assistant (2026.11.1,
  2026.12.0 and 2026.12.3) requires `Pillow==13.0.0`. Accepted in
  `requirements_test.txt` and `requirements_ha.txt`, for the same uses as orjson
  above. Not shipped: the Pillow of a user's Home Assistant is a dependency of Home
  Assistant itself. Not exploitable here: the attack needs a crafted image and an
  `ImageMath` operation on it, while neither the integration nor its tests import
  Pillow or open an image. Same compensating controls as orjson. **Expires
  2027-03-12.** Remove the entries as soon as Home Assistant adopts a fixed Pillow
  release and the locks move to it.

Fixed by upgrading: `requirements_ha.txt` homeassistant 2026.10.2 to 2026.11.1
(Pillow 13.0.0 and uv 0.13.6; 43 advisories). `requirements_test.txt` Pillow
12.3.0 to 13.0.0 (the same 43 advisories): `pytest-homeassistant-custom-component`
0.13.375 pinned `homeassistant==2026.10.4`, which pinned `Pillow==12.3.0`, so the
test lock was compiled with the overrides in `requirements_test.overrides`
(`uv pip compile --override`). The lock stays complete and hash-pinned; CI
installs it with `--no-deps` and pip-audit reads it with `--no-deps
--disable-pip`, because pip's resolver would reject an override as a conflict.
An override is removed when the test lock moves to a Home Assistant release that
ships it: the Pillow override was removed when the tests moved to
`pytest-homeassistant` 2026.12.0 with `homeassistant` 2026.12.0, which ships
Pillow 13.0.0; the overrides file stays, empty, for the next case.

## Verifying a release

Tags such as `0.15.5b1` or `0.15.5rc1` are published as GitHub pre-releases:
HACS offers them only to users who enable beta versions for this repository.

Every release from 0.15.4 on carries, next to `ha-arpav-meteo-idro.zip`:

* `ha-arpav-meteo-idro.cdx.json`: software bill of materials (OWASP CycloneDX)
  of the runtime requirements;
* `SHA256SUMS`: SHA-256 checksums of the ZIP and of the SBOM;
* a build provenance attestation of the ZIP, signed by GitHub Actions, also
  published as `ha-arpav-meteo-idro.intoto.jsonl` (Sigstore bundle, in-toto
  provenance) so it can be checked offline.

```bash
sha256sum -c SHA256SUMS
gh attestation verify ha-arpav-meteo-idro.zip --repo UMMgl/ha-arpav-meteo-idro
# offline, with the bundle downloaded from the same release
gh attestation verify ha-arpav-meteo-idro.zip --repo UMMgl/ha-arpav-meteo-idro --bundle ha-arpav-meteo-idro.intoto.jsonl
```

Workflows are checked by zizmor; OpenSSF Scorecard results are published in code scanning.
