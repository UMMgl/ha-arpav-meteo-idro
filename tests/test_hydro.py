# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Tests for the ARPAV hydrometric parser (no Home Assistant needed)."""

import importlib.util
import pathlib
import sys
from datetime import UTC, datetime, timedelta

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = pathlib.Path(__file__).parent / "fixtures"

# load the module by path: the package __init__ needs Home Assistant
_spec = importlib.util.spec_from_file_location(
    "arpav_hydro", ROOT / "custom_components" / "arpav_meteo_idro" / "hydro.py")
hydro = importlib.util.module_from_spec(_spec)
sys.modules["arpav_hydro"] = hydro
_spec.loader.exec_module(hydro)


def fixture(name: str) -> bytes:
    """Return a fixture file as bytes."""
    return (FIXTURES / name).read_bytes()


def series_of(values, start=datetime(2026, 11, 15, 8, 0, tzinfo=UTC), step=10, thresholds=(1.0, 2.0, 3.0)):
    """Build a level series from raw VM strings."""
    samples = [hydro.HydroSample(start + timedelta(minutes=step * i), hydro.parse_number(v), v)
               for i, v in enumerate(values)]
    return hydro.HydroSeries("1", hydro.TYPE_LEVEL, "Livello", "m", step, thresholds, samples)


# --- primitives -------------------------------------------------------------

@pytest.mark.parametrize(("raw", "expected"), [
    ("1.45", 1.45), ("-0.24", -0.24), (" 8.20 ", 8.2), ("0,5", 0.5),
    (">>", None), ("", None), (None, None), ("nan", None), ("-", None),
])
def test_parse_number(raw, expected):
    """Sentinels and blanks become None, negative values are kept."""
    assert hydro.parse_number(raw) == expected


def test_parse_instant_is_fixed_utc_plus_one():
    """Solar time is UTC+1 in summer too (no DST)."""
    assert hydro.parse_instant("202611150800") == datetime(2026, 11, 15, 7, 0, tzinfo=UTC)
    assert hydro.parse_instant("202607150800") == datetime(2026, 7, 15, 7, 0, tzinfo=UTC)
    assert hydro.parse_instant("bad") is None


def test_split_name():
    """Station names are "<river> a <place>"."""
    assert hydro.split_name("Bacchiglione a Ponte San Nicolo'") == ("Bacchiglione", "Ponte San Nicolo'")
    assert hydro.split_name("Senza separatore") == (None, None)


# --- registry ---------------------------------------------------------------

def test_registry_lists_the_bacchiglione_stations():
    """The registry gives the seven Bacchiglione stations with coordinates and file."""
    stations = hydro.parse_registry(fixture("stazioni_idro.xml"))
    bacchiglione = {s.station_id: s for s in stations if s.river == "Bacchiglione"}
    assert set(bacchiglione) == {"276", "287", "303", "308", "333", "334", "595"}
    bovolenta = bacchiglione["287"]
    assert bovolenta.place == "Bovolenta"
    assert bovolenta.link == "0287.xml"
    assert bovolenta.url.endswith("/0287.xml")
    assert bovolenta.latitude == pytest.approx(45.27243536)
    assert bovolenta.longitude == pytest.approx(11.9389414)
    assert "Bacchiglione" in hydro.rivers(stations)


def test_registry_recognizes_both_station_name_connectors():
    """Parse station names from the registry written with either a or ad."""
    stations = {s.station_id: (s.river, s.place) for s in hydro.parse_registry(fixture("stazioni_idro.xml"))}
    assert stations["287"] == ("Bacchiglione", "Bovolenta")
    assert stations["664"] == ("Canal Bianco", "Adria")
    assert stations["649"] == ("Cordevole", "Agordo")
    assert stations["684"] == ("Cordevole", "Alleghe")
    assert stations["554"] == ("Muson dei Sassi", "Asolo")


# --- station files ----------------------------------------------------------

def test_bovolenta_level_series_and_thresholds():
    """Bovolenta: one LIVIDRO series with GUARDIA 5.5/6.5/7.0."""
    data = hydro.parse_station(fixture("0287.xml"))
    assert data.station_id == "287"
    level = data.level_series()
    assert level.sensor_id == "300005755"
    assert level.thresholds == (5.5, 6.5, 7.0)
    assert level.frequency_minutes == 10
    assert level.samples == sorted(level.samples, key=lambda s: s.observed_at)
    assert len(level.valid_samples) == len(level.samples)


def test_vicenza_flow_sentinels_are_skipped():
    """Vicenza publishes '>>' for the flow: no value, never 0."""
    data = hydro.parse_station(fixture("0333.xml"))
    flow = next(s for s in data.series if s.type == hydro.TYPE_FLOW)
    assert flow.samples and all(s.value is None for s in flow.samples)
    assert data.level_series().sensor_id == "300005837"


def test_voltabarozzo_mixed_station_without_thresholds():
    """Voltabarozzo: PREC + LIVIDRO every 30 min, no thresholds."""
    data = hydro.parse_station(fixture("0334.xml"))
    assert {s.type for s in data.series} == {"PREC", hydro.TYPE_LEVEL}
    level = data.level_series()
    assert level.sensor_id == "300005838"
    assert level.thresholds == (None, None, None)
    assert level.frequency_minutes == 30
    reading = hydro.evaluate(level, level.samples[-1].observed_at)
    assert reading.band == hydro.BAND_NO_THRESHOLDS


def test_explicit_sensor_id():
    """A series is selected by ID, not by position."""
    data = hydro.parse_station(fixture("0595.xml"))
    assert data.level_series("300011408").type == hydro.TYPE_LEVEL
    assert data.level_series("300012208") is None  # that one is the flow
    assert data.level_series("999") is None


def test_html_and_wrong_root_are_rejected():
    """HTML pages and unexpected documents raise a parse error."""
    with pytest.raises(hydro.HydroParseError):
        hydro.parse_station(b"<!DOCTYPE html><html><body>maintenance</body></html>")
    with pytest.raises(hydro.HydroParseError):
        hydro.parse_station(fixture("stazioni_idro.xml"))
    with pytest.raises(hydro.HydroParseError):
        hydro.parse_station(b"<CONTENITORE><STAZIONE>")


# --- evaluation ---------------------------------------------------------------

@pytest.mark.parametrize(("level", "band"), [
    ("-0.5", hydro.BAND_BELOW_G1), ("0.99", hydro.BAND_BELOW_G1), ("1.0", hydro.BAND_G1_G2),
    ("1.99", hydro.BAND_G1_G2), ("2.0", hydro.BAND_G2_G3), ("3.0", hydro.BAND_ABOVE_G3), ("9", hydro.BAND_ABOVE_G3),
])
def test_bands(level, band):
    """Bands are closed below: G1 itself is already above G1."""
    series = series_of([level])
    assert hydro.evaluate(series, series.samples[-1].observed_at).band == band


@pytest.mark.parametrize(("values", "trend"), [
    (["1.00", "1.02", "1.04", "1.06"], hydro.TREND_RISING),   # +6 cm
    (["1.00", "1.01", "1.02", "1.04"], hydro.TREND_STEADY),   # +4 cm, below 5 cm
    (["1.00", "1.01", "1.00", "1.01"], hydro.TREND_STEADY),
    (["1.10", "1.08", "1.05", "1.03"], hydro.TREND_FALLING),  # -7 cm
    (["1.00", "1.00", "1.10", "1.00"], hydro.TREND_STEADY),   # a single spike
    (["1.00", "1.03", ">>", "1.06", "1.09"], hydro.TREND_RISING),  # sentinel skipped
])
def test_trend(values, trend):
    """Trend from the regression over 4 valid readings, threshold 5 cm."""
    series = series_of(values)
    assert hydro.evaluate(series, series.samples[-1].observed_at).trend == trend


def test_trend_needs_four_readings():
    """With fewer than 4 valid readings there is no trend."""
    series = series_of(["1.0", "1.5"])
    reading = hydro.evaluate(series, series.samples[-1].observed_at)
    assert reading.change is None and reading.trend is None


def test_last_sample_invalid_keeps_last_valid_value():
    """A trailing sentinel keeps the previous value and flags the quality."""
    series = series_of(["1.0", "1.1", ">>"])
    reading = hydro.evaluate(series, series.samples[-1].observed_at)
    assert reading.level == 1.1
    assert reading.observed_at == series.samples[1].observed_at
    assert reading.last_sample_valid is False
    assert reading.quality == hydro.QUALITY_LAST_INVALID


def test_stale_and_missing():
    """Old readings are stale (never green); no reading is missing."""
    series = series_of(["0.5"])
    later = series.samples[-1].observed_at + timedelta(minutes=91)
    reading = hydro.evaluate(series, later)
    assert reading.band == hydro.BAND_STALE and reading.trend is None
    assert hydro.evaluate(series_of([">>"]), later).band == hydro.BAND_MISSING
    assert hydro.evaluate(None, later).band == hydro.BAND_MISSING


@pytest.mark.parametrize("thresholds", [(1.0, 2.2, 3.2), (3.0, 4.6, 5.4), (5.5, 6.5, 7.0)])
def test_chart_axis_puts_g1_at_60_and_g3_at_90(thresholds):
    """The normalized scale gives every station the same visual reference."""
    low, high = hydro.chart_axis(thresholds)
    position = lambda v: (v - low) / (high - low)  # noqa: E731
    assert position(thresholds[0]) == pytest.approx(0.6, abs=0.01)
    assert position(thresholds[2]) == pytest.approx(0.9, abs=0.01)


def test_chart_axis_without_thresholds():
    """No published thresholds, no reference scale."""
    assert hydro.chart_axis((None, None, None)) is None
    assert hydro.chart_axis((2.0, 2.0, 1.0)) is None


def test_default_stale_minutes():
    """30-minute series get more room than the 90-minute default."""
    assert hydro.default_stale_minutes(series_of(["1"], step=10)) == 90
    assert hydro.default_stale_minutes(series_of(["1"], step=30)) == 120


# --- hourly statistics ----------------------------------------------------------

def test_hourly_statistics_from_real_file():
    """Hours are complete, in UTC, and only those ended before the cut-off."""
    level = hydro.parse_station(fixture("0287.xml")).level_series()
    cut = level.samples[-1].observed_at.replace(minute=0)
    stats = hydro.hourly_statistics(level, before=cut)
    assert stats
    assert all(s["start"].tzinfo is not None and s["start"].minute == 0 for s in stats)
    assert all(s["start"] + timedelta(hours=1) <= cut for s in stats)
    assert all(s["min"] <= s["mean"] <= s["max"] for s in stats)
    assert stats == sorted(stats, key=lambda s: s["start"])


def test_hourly_statistics_skips_sentinels_and_thin_hours():
    """Sentinels are ignored; an hour with fewer than 3 readings is dropped."""
    series = series_of(["1.0", ">>", "1.2", "1.4", "2.0", "2.2"], start=datetime(2026, 11, 15, 8, 0, tzinfo=UTC), step=15)
    stats = hydro.hourly_statistics(series)
    assert [s["start"].hour for s in stats] == [8]
    assert stats[0]["mean"] == pytest.approx(1.2) and stats[0]["min"] == 1.0 and stats[0]["max"] == 1.4


def test_hourly_statistics_thirty_minute_series():
    """A 30-minute series has 2 readings an hour and is still archived."""
    level = hydro.parse_station(fixture("0334.xml")).level_series()
    assert hydro.hourly_statistics(level)


# --- untrusted registry data (OWASP A10 / ASVS input validation) ---------------

@pytest.mark.parametrize(("link", "station_id", "expected"), [
    ("0287.xml", "287", "0287.xml"),
    (" 0287.xml ", "287", "0287.xml"),
    (None, "287", "0287.xml"),
    ("", "287", "0287.xml"),
    ("../../etc/passwd", "287", "0287.xml"),
    ("//evil.example/x.xml", "287", "0287.xml"),
    ("0287.xml?x=1", "287", "0287.xml"),
    ("https://evil.example/0287.xml", "287", "0287.xml"),
    ("0287.xml/../../admin", "287", "0287.xml"),
])
def test_station_file_accepts_only_plain_numeric_names(link, station_id, expected):
    """A tampered LINKSTAZ never changes the requested path: the ID is used instead."""
    assert hydro.station_file(link, station_id) == expected
    assert hydro.station_url(link, station_id) == f"{hydro.XML_BASE}/{expected}"


@pytest.mark.parametrize("station_id", ["", "abc", "1/2", "../1", "1234567"])
def test_station_file_rejects_invalid_ids(station_id):
    """Without a valid LINKSTAZ, an invalid station ID is an error, not a URL."""
    with pytest.raises(hydro.HydroParseError):
        hydro.station_file("../bad", station_id)


def test_registry_skips_stations_with_invalid_ids_and_sanitizes_links():
    """Registry entries with non-numeric IDs are skipped; bad links fall back to the ID."""
    document = (
        b"<METEOGRAMMI>"
        b"<STAZIONE><IDSTAZ>287</IDSTAZ><NOME>Fiume a Luogo</NOME><LINKSTAZ>../../x</LINKSTAZ></STAZIONE>"
        b"<STAZIONE><IDSTAZ>../1</IDSTAZ><NOME>Altro a Posto</NOME><LINKSTAZ>0001.xml</LINKSTAZ></STAZIONE>"
        b"</METEOGRAMMI>"
    )
    stations = hydro.parse_registry(document)
    assert [(s.station_id, s.link) for s in stations] == [("287", "0287.xml")]
    assert stations[0].url == f"{hydro.XML_BASE}/0287.xml"


@pytest.mark.parametrize(("raw", "expected"), [
    ("Bacchiglione a Ponte San Nicolo'", "Bacchiglione a Ponte San Nicolò"),
    ("Perche' Citta' Virtu' Cosi' Lunedi'", "Perchè Città Virtù Così Lunedì"),
    ("Nicolo\u2019", "Nicolò"),
    ("NICOLO'", "NICOLÒ"),
    ("Nicolo', Padova", "Nicolò, Padova"),
    # elisions and plain names are left alone
    ("Sant'Antonio", "Sant'Antonio"),
    # Veneto truncations (casa, Po) are not accents; only the whole word
    ("Ca' Bianca", "Ca' Bianca"),
    ("CA' Bianca", "CA' Bianca"),
    ("Fiume a Ca’ Sabbioni", "Fiume a Ca’ Sabbioni"),
    ("Po' a Piacenza", "Po' a Piacenza"),
    ("Fiume a Ca' Nicolo'", "Fiume a Ca' Nicolò"),
    ("Cica' Bianca, Spo'", "Cicà Bianca, Spò"),
    ("Bacchiglione a L'Aquila", "Bacchiglione a L'Aquila"),
    ("Bacchiglione a Vicenza", "Bacchiglione a Vicenza"),
    ("", ""),
])
def test_normalize_name(raw, expected):
    """A vowel + apostrophe ending a word becomes the accented vowel."""
    assert hydro.normalize_name(raw) == expected
    assert hydro.normalize_name(expected) == expected  # idempotent


def test_registry_names_are_normalized_but_ids_and_river_are_not():
    """Only the display names change: the station ID and the river stay as published."""
    document = (
        b"<METEOGRAMMI><STAZIONE><IDSTAZ>595</IDSTAZ>"
        b"<NOME>Bacchiglione a Ponte San Nicolo'</NOME><LINKSTAZ>0595.xml</LINKSTAZ></STAZIONE></METEOGRAMMI>"
    )
    (station,) = hydro.parse_registry(document)
    assert station.station_id == "595"
    assert station.river == "Bacchiglione"
    assert station.name == "Bacchiglione a Ponte San Nicolò"
    assert station.place == "Ponte San Nicolò"


def test_station_file_name_is_normalized():
    """The station file carries the same apostrophe."""
    data = hydro.parse_station(fixture("0595.xml"))
    assert "'" not in (data.name or "")


@pytest.mark.parametrize(("text", "expected"), [
    (None, {}),
    ("", {}),
    ("  ", {}),
    ("334=10", {"334": 10.0}),
    ("334 = 10, 595=7.5", {"334": 10.0, "595": 7.5}),
    ("334=10;595=7.5", {"334": 10.0, "595": 7.5}),
    ("334=100", {"334": 100.0}),
    ("334=0.5,", {"334": 0.5}),
])
def test_parse_axis_ceilings_valid(text, expected):
    """Well formed ceilings, separated by commas or semicolons."""
    assert hydro.parse_axis_ceilings(text) == expected


@pytest.mark.parametrize("text", [
    "334", "334=", "=10", "x=10", "334=abc", "334=0", "334=-1", "334=100.5", "334=nan", "334=inf", "../1=5",
    "595=7,5",  # the comma separates entries: the decimal separator is the dot
])
def test_parse_axis_ceilings_invalid(text):
    """Malformed, non positive, too large or non finite values make the text invalid."""
    assert hydro.parse_axis_ceilings(text) is None


def test_format_axis_ceilings_roundtrip():
    """The text form parses back to the same ceilings."""
    ceilings = {"334": 10.0, "595": 7.5}
    assert hydro.format_axis_ceilings(ceilings) == "334=10, 595=7.5"
    assert hydro.parse_axis_ceilings(hydro.format_axis_ceilings(ceilings)) == ceilings
    assert hydro.format_axis_ceilings({}) == ""


@pytest.mark.parametrize("raw", ["20261115080", "2026111508", "2026111580", "202611158 0", "٢٠٢٦١١١٥٠٨٠٠"])
def test_parse_instant_requires_twelve_ascii_digits(raw):
    """Regression (found by fuzzing): strptime accepted truncated/unpadded instants."""
    assert hydro.parse_instant(raw) is None


# --- recent samples for charts ----------------------------------------------

def test_recent_samples_real_file_is_24_hours_of_10_minute_points():
    """A real 10-minute station gives ~144 compact [iso, value] pairs, oldest first."""
    series = hydro.parse_station(fixture("0287.xml")).level_series()
    recent = hydro.recent_samples(series)
    assert 100 <= len(recent) <= 145
    assert all(len(point) == 2 and isinstance(point[1], float) for point in recent)
    stamps = [datetime.fromisoformat(point[0]) for point in recent]
    assert stamps == sorted(stamps)
    assert stamps[-1] - stamps[0] <= timedelta(hours=24)
    assert stamps[-1] == series.valid_samples[-1].observed_at
    assert stamps[1] - stamps[0] == timedelta(minutes=10)
    assert recent[0][0].endswith("+00:00")


def test_recent_samples_skips_sentinels_and_keeps_negative_values():
    """A sentinel leaves a gap, never a zero; negative levels are real."""
    series = series_of(["0.5", ">>", "-0.24", "0.6"])
    assert [p[1] for p in hydro.recent_samples(series)] == [0.5, -0.24, 0.6]


def test_recent_samples_window_ends_at_last_valid_sample():
    """Older points fall out of the window, anchored on the newest valid sample."""
    series = series_of([str(i / 100) for i in range(200)])  # 200 samples, 10 min apart
    recent = hydro.recent_samples(series)
    assert len(recent) == 145  # 24 h inclusive of both ends
    assert recent[-1][1] == 1.99
    assert hydro.recent_samples(series, hours=1)[0][1] == 1.93


def test_recent_samples_is_bounded():
    """The size limit keeps the newest points."""
    series = series_of(["1.0"] * 20)
    recent = hydro.recent_samples(series, max_points=5)
    assert len(recent) == 5
    assert datetime.fromisoformat(recent[-1][0]) == series.samples[-1].observed_at
    assert len(hydro.recent_samples(series_of(["1"] * 400, step=1))) == hydro.MAX_RECENT_SAMPLES


def test_recent_samples_empty_cases():
    """No series, no valid sample or a zero limit give an empty list."""
    assert hydro.recent_samples(None) == []
    assert hydro.recent_samples(series_of([">>", "-"])) == []
    assert hydro.recent_samples(series_of(["1.0"]), max_points=0) == []


def test_flow_series_of_a_station_with_discharge():
    """Ponte San Nicolò publishes a PORTATA series next to the level."""
    data = hydro.parse_station(fixture("0595.xml"))
    flow = data.flow_series()
    assert flow is not None and flow.sensor_id == "300012208"
    last = hydro.last_valid_sample(flow)
    assert last is not None and last.value == pytest.approx(24.12)
    assert last.observed_at == datetime(2026, 11, 15, 7, 0, tzinfo=UTC)


def test_flow_series_absent_or_only_sentinels():
    """Bovolenta has no PORTATA series; Vicenza has one made only of sentinels."""
    assert hydro.parse_station(fixture("0287.xml")).flow_series() is None
    vicenza = hydro.parse_station(fixture("0333.xml")).flow_series()
    assert vicenza is not None
    assert hydro.last_valid_sample(vicenza) is None
    assert hydro.last_valid_sample(None) is None


def test_flow_series_must_be_unambiguous():
    """Two PORTATA series in one file: no guess, like the level."""
    data = hydro.parse_station(fixture("0595.xml"))
    flow = data.flow_series()
    assert flow is not None
    data.series.append(flow)
    assert data.flow_series() is None


def _station(station_id, river, lat, lon, place="Somewhere"):
    return hydro.HydroStation(
        station_id=station_id, name=f"{river} a {place}", river=river, place=place,
        latitude=lat, longitude=lon, link=f"{int(station_id):04d}.xml")


PADOVA = (45.4064, 11.8768)


def test_haversine():
    """Distances are in kilometres."""
    assert hydro.haversine(45.0, 11.0, 45.0, 11.0) == 0
    assert hydro.haversine(45.0, 11.0, 46.0, 11.0) == pytest.approx(111.2, abs=0.5)


@pytest.mark.parametrize(("lat", "lon", "usable"), [
    (45.4, 11.9, True),
    (0.0, 12.0, True),
    (45.4, 0.0, True),
    (None, 11.9, False),
    (45.4, None, False),
    (0.0, 0.0, False),
    (float("nan"), 11.9, False),
    (45.4, float("inf"), False),
    (91.0, 11.9, False),
    (45.4, 181.0, False),
])
def test_has_home_position(lat, lon, usable):
    """None, NaN, out-of-range and (0, 0) are not a home position."""
    assert hydro.has_home_position(lat, lon) is usable


def test_station_distance():
    """A station without coordinates or a missing home has no distance."""
    near = _station("1", "A", 45.4064, 11.8868)
    assert hydro.station_distance(near, *PADOVA) == pytest.approx(0.78, abs=0.05)
    assert hydro.station_distance(_station("2", "A", None, 11.9), *PADOVA) is None
    assert hydro.station_distance(_station("3", "A", 45.4, None), *PADOVA) is None
    for bad in ((91.0, 11.9), (45.4, 181.0), (float("nan"), 11.9), (0.0, 0.0)):
        assert hydro.station_distance(_station("4", "A", *bad), *PADOVA) is None
    assert hydro.station_distance(near, None, None) is None
    assert hydro.station_distance(near, 0.0, 0.0) is None


def test_rivers_by_distance_orders_by_nearest_station():
    """A river is as far as its nearest station."""
    stations = [
        _station("1", "Piave", 46.1, 12.2),
        _station("2", "Brenta", 45.45, 11.90),
        _station("3", "Brenta", 45.40, 12.01),
        _station("4", "Bacchiglione", 45.39, 11.91),
        _station("5", "Bacchiglione", 45.20, 11.90),
    ]
    result = hydro.rivers_by_distance(stations, *PADOVA)
    assert [name for name, _ in result] == ["Bacchiglione", "Brenta", "Piave"]
    nearest = dict(result)
    # a river is as far as its nearest station, not its first or last one
    assert nearest["Bacchiglione"] == pytest.approx(hydro.haversine(*PADOVA, 45.39, 11.91))
    assert nearest["Brenta"] == pytest.approx(hydro.haversine(*PADOVA, 45.45, 11.90))
    assert nearest["Bacchiglione"] < nearest["Brenta"] < nearest["Piave"]


def test_rivers_by_distance_tie_keeps_alphabetical_order():
    """Equal distances keep the alphabetical order."""
    stations = [_station("1", "Zeta", 45.5, 11.9), _station("2", "alfa", 45.5, 11.9)]
    assert [n for n, _ in hydro.rivers_by_distance(stations, *PADOVA)] == ["alfa", "Zeta"]


def test_rivers_by_distance_rivers_without_coordinates_come_last():
    """Rivers with no coordinates follow, alphabetically."""
    stations = [
        _station("1", "Adige", None, None),
        _station("2", "Brenta", None, 11.9),
        _station("3", "Piave", 46.1, 12.2),
        _station("4", "Po", 44.9, 12.4),
        _station("5", "Adige", 45.4, None),
    ]
    result = hydro.rivers_by_distance(stations, *PADOVA)
    assert [n for n, _ in result][:2] == ["Po", "Piave"]
    assert [km is None for _, km in result] == [False, False, True, True]
    assert [n for n, _ in result][2:] == ["Adige", "Brenta"]


def test_rivers_by_distance_treats_out_of_range_coordinates_as_missing():
    """A malformed station position must not give its river a nonsensical distance."""
    stations = [_station("1", "Adige", 450.0, 11.9), _station("2", "Brenta", 46.0, 12.0)]
    assert hydro.rivers_by_distance(stations, *PADOVA)[1] == ("Adige", None)


@pytest.mark.parametrize(("lat", "lon"), [(95.0, 11.9), (-95.0, 11.9), (45.4, 200.0), (45.4, -200.0)])
def test_out_of_range_station_gets_no_distance_and_does_not_change_the_order(lat, lon):
    """Latitude 95 or longitude 200 is rejected: no distance, and the river order is unaffected."""
    bad = _station("9", "Adige", lat, lon)
    assert hydro.station_distance(bad, *PADOVA) is None
    good = [_station("1", "Piave", 46.1, 12.2), _station("2", "Brenta", 45.45, 11.90)]
    assert hydro.rivers_by_distance([bad, *good], *PADOVA) == [
        *hydro.rivers_by_distance(good, *PADOVA), ("Adige", None)]
    # a valid station of the same river still gives the river its distance
    mixed = [bad, _station("3", "Adige", 46.5, 12.5), *good]
    assert dict(hydro.rivers_by_distance(mixed, *PADOVA))["Adige"] == pytest.approx(
        hydro.haversine(*PADOVA, 46.5, 12.5))


def test_rivers_by_distance_skips_stations_without_a_river():
    """Stations without a river name are ignored."""
    stations = [_station("1", "Adige", 45.4, 11.9),
                hydro.HydroStation("2", "Orphan", None, None, 45.4, 11.9, "0002.xml")]
    assert hydro.rivers_by_distance(stations, *PADOVA) == [("Adige", pytest.approx(
        hydro.haversine(*PADOVA, 45.4, 11.9)))]


@pytest.mark.parametrize("home", [(None, None), (0.0, 0.0), (None, 11.9), (45.4, None)])
def test_rivers_by_distance_without_home_is_alphabetical(home):
    """No usable home: today's alphabetical list, no distances."""
    stations = [_station("1", "Piave", 46.1, 12.2), _station("2", "adige", 45.4, 11.0),
                _station("3", "Brenta", 45.45, 11.9)]
    assert hydro.rivers_by_distance(stations, *home) == [("adige", None), ("Brenta", None), ("Piave", None)]
    assert [n for n, _ in hydro.rivers_by_distance(stations, *home)] == hydro.rivers(stations)


def test_rivers_by_distance_on_the_registry_fixture():
    """Real registry: Bacchiglione and Brenta are the nearest to Padova."""
    stations = hydro.parse_registry(fixture("stazioni_idro.xml"))
    result = hydro.rivers_by_distance(stations, *PADOVA)
    assert [n for n, _ in result][:2] == ["Bacchiglione", "Brenta"]
    assert sorted(n for n, _ in result) == sorted(hydro.rivers(stations))
    assert [km for _, km in result] == sorted(km for _, km in result if km is not None) + \
        [None] * sum(km is None for _, km in result)


# --- instants out of range and in the future (blind review RC-02, RC-03) -------------

def _station_xml(*instants_and_values, level_id="1"):
    rows = "".join(f'<DATI ISTANTE="{i}"><VM>{v}</VM></DATI>' for i, v in instants_and_values)
    return (
        '<?xml version="1.0" encoding="ISO-8859-1"?><CONTENITORE><STAZIONE><IDSTAZ>1</IDSTAZ>'
        f"<SENSORE><ID>{level_id}</ID><TYPE>LIVIDRO</TYPE><FREQ>10</FREQ>"
        "<GUARDIA1>1.0</GUARDIA1><GUARDIA2>2.0</GUARDIA2><GUARDIA3>3.0</GUARDIA3>"
        f"{rows}</SENSORE></STAZIONE></CONTENITORE>"
    ).encode("latin-1")


@pytest.mark.parametrize("raw", ["000101010000", "000101010059"])
def test_an_instant_with_no_utc_equivalent_is_malformed_not_an_exception(raw):
    """RC-03: 0001-01-01 solar time is before the UTC minimum: None, not OverflowError."""
    assert hydro.parse_instant(raw) is None


def test_one_overflowing_instant_drops_only_that_sample():
    """RC-03: the other samples of the same file are kept."""
    data = hydro.parse_station(_station_xml(
        ("000101010000", "9.9"), ("202611150750", "1.40"), ("202611150800", "1.45")))
    assert [s.value for s in data.level_series().samples] == [1.40, 1.45]


def test_an_overflowing_run_instant_is_none():
    """RC-03: the same instant in the header elements gives None too."""
    document = (
        '<?xml version="1.0"?><CONTENITORE><ISTANTERUN>000101010000</ISTANTERUN>'
        "<STAZIONE><IDSTAZ>1</IDSTAZ></STAZIONE></CONTENITORE>"
    )
    assert hydro.parse_station(document).generated_at is None


NOW = datetime(2026, 11, 15, 7, 20, tzinfo=UTC)  # 08:20 solar time


GENERATED = datetime(2026, 11, 15, 7, 18, tzinfo=UTC)  # ISTANTERUN 08:18 solar time


AHEAD = datetime(2026, 11, 15, 7, 50, tzinfo=UTC)  # a run instant 30 minutes ahead of NOW (summer-like file)


@pytest.mark.parametrize(
    ("instant", "kept"),
    [
        ("202611150859", True),   # run instant + 9 minutes
        ("202611150900", True),   # run instant + 10 minutes exactly: kept (<=, as in rain.py)
        ("202611150901", False),  # run instant + 11 minutes, and 41 minutes ahead of the clock
        ("999912312300", False),  # year 9999
    ],
)
def test_without_future_boundary_against_the_run_instant(instant, kept):
    """RC-02: past the run instant plus 10 minutes, and ahead of the clock, a sample was never published."""
    series = hydro.parse_station(_station_xml(("202611150800", "1.45"), (instant, "9.0"))).level_series()
    result = hydro.without_future(series, NOW, AHEAD)
    assert [s.value for s in result.samples] == ([1.45, 9.0] if kept else [1.45])
    assert len(series.samples) == 2  # the input is not modified


@pytest.mark.parametrize(
    ("instant", "kept"),
    [
        ("202611150829", True),   # 07:29 UTC: 9 minutes ahead of the clock, after the 07:18 run instant + 10
        ("202611150830", True),   # clock + 10 minutes exactly: kept
        ("202611150831", False),  # clock + 11 minutes, run instant + 13: a future sample
    ],
)
def test_the_run_instant_never_drops_what_is_not_ahead_of_the_clock(instant, kept):
    """A sample up to clock + 10 minutes stays whatever the header says (RC-02 follow-up)."""
    series = hydro.parse_station(_station_xml(("202611150800", "1.45"), (instant, "9.0"))).level_series()
    result = hydro.without_future(series, NOW, GENERATED)
    assert [s.value for s in result.samples] == ([1.45, 9.0] if kept else [1.45])


@pytest.mark.parametrize(
    ("instant", "kept"),
    [
        ("202611151019", True),   # 09:19 UTC, 1 h 59 min ahead of the clock
        ("202611151021", False),  # 2 h 01 min ahead of the clock
    ],
)
def test_without_future_boundary_against_the_clock_without_a_run_instant(instant, kept):
    """Without ISTANTERUN only the clock bound applies: 2 hours, whatever the ARPAV time convention."""
    series = hydro.parse_station(_station_xml(("202611150800", "1.45"), (instant, "9.0"))).level_series()
    result = hydro.without_future(series, NOW)
    assert [s.value for s in result.samples] == ([1.45, 9.0] if kept else [1.45])


def test_a_far_future_run_instant_does_not_widen_the_clock_bound():
    """A bad ISTANTERUN cannot vouch for a bad sample: the clock bound still applies."""
    series = hydro.parse_station(_station_xml(("202611150800", "1.45"), ("999912312300", "9.0"))).level_series()
    far = datetime(9999, 12, 31, 22, 0, tzinfo=UTC)
    assert [s.value for s in hydro.without_future(series, NOW, far).samples] == [1.45]


def test_summer_data_stamped_in_local_time_are_not_dropped():
    """If ARPAV wrote UTC+2 in summer, fresh samples look about an hour ahead: they must stay.

    The 12:05 UTC sample is stamped 14:05 (CEST) and read as 13:05 UTC, 65 minutes ahead of the
    clock; the run instant (14:10) shifts the same way, so the file is self-consistent.
    """
    now = datetime(2026, 7, 15, 12, 0, tzinfo=UTC)
    document = (
        '<?xml version="1.0"?><CONTENITORE><ISTANTERUN>202607151410</ISTANTERUN>'
        "<STAZIONE><IDSTAZ>1</IDSTAZ><SENSORE><ID>1</ID><TYPE>LIVIDRO</TYPE>"
        '<DATI ISTANTE="202607151355"><VM>1.40</VM></DATI><DATI ISTANTE="202607151405"><VM>1.45</VM></DATI>'
        "</SENSORE></STAZIONE></CONTENITORE>"
    )
    data = hydro.parse_station(document)
    series = hydro.without_future(data.level_series(), now, data.generated_at)
    assert [s.value for s in series.samples] == [1.40, 1.45]
    assert series.samples[-1].observed_at - now == timedelta(minutes=65)


def test_the_discharge_series_is_filtered_like_the_level():
    """RC-02: the PORTATA series goes through the same filter (the coordinator applies it to both)."""
    document = (
        '<?xml version="1.0"?><CONTENITORE><ISTANTERUN>202611150818</ISTANTERUN>'
        "<STAZIONE><IDSTAZ>1</IDSTAZ><SENSORE><ID>9</ID><TYPE>PORTATA</TYPE>"
        '<DATI ISTANTE="202611150800"><VM>55.0</VM></DATI><DATI ISTANTE="999912312300"><VM>99.0</VM></DATI>'
        "</SENSORE></STAZIONE></CONTENITORE>"
    )
    data = hydro.parse_station(document)
    flow = hydro.without_future(data.flow_series(), NOW, data.generated_at)
    assert [s.value for s in flow.samples] == [55.0]


def test_without_future_returns_the_same_series_when_nothing_is_ahead():
    """Normal data are left alone (the same object comes back)."""
    series = hydro.parse_station(_station_xml(("202611150750", "1.40"), ("202611150800", "1.45"))).level_series()
    assert hydro.without_future(series, NOW) is series
    assert hydro.without_future(None, NOW) is None


def test_a_future_sample_never_becomes_the_reading():
    """RC-02: evaluate() on the filtered series reports the last real sample as valid and current."""
    series = hydro.parse_station(_station_xml(
        ("202611150800", "1.45"), ("999912312300", "1.5"))).level_series()
    reading = hydro.evaluate(hydro.without_future(series, NOW), NOW)
    assert reading.level == 1.45
    assert reading.observed_at == datetime(2026, 11, 15, 7, 0, tzinfo=UTC)
    assert reading.age_minutes == 20.0
    # the unfiltered series is the bug: negative age, a future "newest" observation
    poisoned = hydro.evaluate(series, NOW)
    assert poisoned.observed_at.year == 9999
    assert poisoned.age_minutes < 0


def test_a_series_made_only_of_future_samples_has_no_valid_sample():
    """RC-02: nothing usable is left, so the station is not read as fresh."""
    series = hydro.parse_station(_station_xml(("999912312300", "1.5"))).level_series()
    assert hydro.last_valid_sample(hydro.without_future(series, NOW)) is None


def _two_real_samples():
    """Real samples at 07:50 and 08:00 solar time (06:50 and 07:00 UTC), 30 and 20 minutes old at NOW."""
    return hydro.parse_station(_station_xml(("202611150750", "1.40"), ("202611150800", "1.45"))).level_series()


def test_a_stale_run_instant_is_ignored_and_the_real_samples_stay():
    """A cached header, days old, must not drop genuine samples: only the clock bound applies."""
    series = _two_real_samples()
    stale = datetime(2026, 11, 14, 7, 18, tzinfo=UTC)
    assert hydro.without_future(series, NOW, stale) is series
    assert hydro.dropped_count(series, hydro.without_future(series, NOW, stale)) == 0


def test_a_stale_run_instant_still_leaves_the_clock_bound():
    """Ignoring the header does not accept a future sample."""
    series = hydro.parse_station(_station_xml(("202611150800", "1.45"), ("999912312300", "9.0"))).level_series()
    stale = datetime(2026, 11, 14, 7, 18, tzinfo=UTC)
    assert [s.value for s in hydro.without_future(series, NOW, stale).samples] == [1.45]


def test_a_run_instant_one_hour_behind_keeps_the_recent_samples():
    """A header written in UTC (one hour behind the solar samples) must not hide recent data."""
    series = _two_real_samples()
    utc_header = datetime(2026, 11, 15, 6, 18, tzinfo=UTC)  # 07:18 written in UTC, read as 07:18 solar
    assert hydro.without_future(series, NOW, utc_header) is series
    assert hydro.dropped_count(series, hydro.without_future(series, NOW, utc_header)) == 0


def test_a_run_instant_one_hour_behind_still_drops_a_future_sample():
    """With that same header, a sample genuinely ahead of the clock is still ignored and counted."""
    series = hydro.parse_station(_station_xml(
        ("202611150750", "1.40"), ("202611150800", "1.45"),
        ("202611150950", "9.0"),  # 08:50 UTC: 1 h 30 ahead of the clock, inside the 2 hour bound
    )).level_series()
    utc_header = datetime(2026, 11, 15, 6, 18, tzinfo=UTC)
    assert [s.value for s in hydro.without_future(series, NOW, utc_header).samples] == [1.40, 1.45]
    assert hydro.dropped_count(series, hydro.without_future(series, NOW, utc_header)) == 1


def test_a_consistent_header_drops_nothing_and_reports_nothing():
    """The normal file (run 08:18 solar, last sample 08:00): nothing is dropped, nothing is reported."""
    series = _two_real_samples()
    assert hydro.without_future(series, NOW, GENERATED) is series
    assert hydro.dropped_count(series, hydro.without_future(series, NOW, GENERATED)) == 0
    assert hydro.dropped_count(None, hydro.without_future(None, NOW, GENERATED)) == 0
    assert hydro.dropped_count(series, hydro.without_future(series, NOW, None)) == 0
