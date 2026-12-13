# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Gianluca Nardin (@UMMgl)
"""Generate example dashboard views for the hydrometric stations of a river.

Usage: python generate_hydro_dashboard.py [--lang en|it] [--full] [--chart-max ID=m,...]
       [--y-axis all|no-row|off] > view.yaml

* basic: table, 24-hour charts (every sample ARPAV publishes, usually 10 minutes apart, from the ``samples_24h``
  attribute of the level sensor) and 72-hour hourly Recorder means
* --full: also legend, alert badges and a period selector (last 6 hours / day /
  week / month), which needs the helper of ``helpers_bacchiglione*.yaml``
* --lang: entity IDs as created by Home Assistant in that language, and the
  texts of the view (headings, table, legend, period labels); the English view
  needs ``helpers_bacchiglione_en.yaml``, the Italian one ``helpers_bacchiglione.yaml``
* --y-axis: the vertical scale in metres, two decimals (default ``all``: every
  chart shows it); ``no-row`` hides it only in the side-by-side row of wide
  screens, where each chart is narrow, ``off`` hides it everywhere
* --chart-max: axis maximum of the stations without thresholds, i.e. the value
  of the ``chart_max_m`` attribute of their Status sensor, which the integration
  takes from the "axis ceiling" option (default ``334=10``, as in the README)

The charts use the normalized scale of the integration: the first alert
threshold (G1) at 60% and the third (G3) at 90% of the height, so every station
is read against its own thresholds. Missing measurements stay visible as gaps.
Requires the ApexCharts card (HACS).
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "arpav_meteo_idro"))
import hydro  # noqa: E402

# station id, device name (as ARPAV writes it: the entity IDs derive from it),
# thresholds as published by ARPAV (None: not published). Upstream first.
STATIONS = [
    ("276", "Bacchiglione a Ponte Marchese", (1.0, 2.2, 3.2)),
    ("333", "Bacchiglione a Vicenza", (3.0, 4.6, 5.4)),
    ("303", "Bacchiglione a Longare", (3.8, 5.0, 6.3)),
    ("308", "Bacchiglione a Montegalda", (3.0, 5.5, 6.5)),
    ("334", "Bacchiglione a Padova Voltabarozzo", None),
    ("595", "Bacchiglione a Ponte San Nicolo'", None),
    ("287", "Bacchiglione a Bovolenta", (5.5, 6.5, 7.0)),
]
# short names for the headers of the narrow charts of the side-by-side row (the table and the
# other charts keep the full names); a station that is not listed keeps its full name
SHORT_NAMES = {"276": "P. Marchese", "333": "Vicenza", "303": "Longare", "308": "Montegalda",
               "334": "Voltabarozzo", "595": "S. Nicolò", "287": "Bovolenta"}
# chart_max_m of the stations without thresholds (None: the sensor has none);
# changed with --chart-max
CHART_MAX: dict[str, float] = {"334": 10.0}
# entity names in the language of the installation
SUFFIXES = {
    "en": {"level": "water_level", "status": "status"},
    "it": {"level": "livello_idrometrico", "status": "stato"},
}
LEVEL_SUFFIX = SUFFIXES["en"]["level"]
# G2 and G3 can be close: their labels sit at opposite ends of the lines, so they never overlap
LABEL_SIDE = {"g1": {}, "g2": {"position": "left", "textAnchor": "start"}, "g3": {}}
COLORS = {"below": "#1e88e5", "g1": "#fbc02d", "g2": "#ef6c00", "g3": "#c62828"}
# marker for "draw every sample of the level sensor": the attribute is not
# recorded, so it feeds the last 24 hours only; longer periods use the Recorder
SAMPLES = "samples_24h"
SAMPLES_WINDOW = "samples_24h_window"  # same samples, cut to the graph span
Y_AXIS_MODES = ("all", "no-row", "off")
Y_AXIS = "all"
# the helper of the period selector, one per language (the options are the period labels)
PERIOD_HELPERS = {"en": "input_select.bacchiglione_chart_period", "it": "input_select.bacchiglione_periodo_grafici"}
# every text the user reads, per language; the options of the helpers must equal "periods"
TEXTS = {
    "en": {
        "periods": ["Last 6 hours", "Last day", "Last week", "Last month"],
        "table_head": "| Station | Level | Status | Age (min) | Trend |",
        "h_levels": "ARPAV levels (upstream → downstream)",
        "h_24h": "Last 24 hours, monitored stations from upstream to downstream",
        "h_72h": "Last 72 hours, hourly means from the Recorder",
        "h_legend": "Legend",
        "h_thresholds": "Monitored stations from upstream to downstream (with thresholds)",
        "period": "Period",
        "level": "Level",
        "hourly_mean": "Hourly mean",
        "source": "<small>Source: ARPAV, automatic non-validated data, CC BY 4.0. Not a warning service.</small>",
        "legend": (
            "<small>**Charts**: blue area below G1, yellow above G1, orange above G2, red above G3; "
            "normalized scale with G1 at 60% and G3 at 90% of the height (it widens if the level leaves it); "
            "gaps are missing measurements.<br>"
            '**Status**: <font color="#2e7d32">⬤</font> below G1 · <font color="#fbc02d">⬤</font> G1–G2 · '
            '<font color="#ef6c00">⬤</font> G2–G3 · <font color="#c62828">⬤</font> from G3 · '
            '<font color="#9e9e9e">⬤</font> thresholds not published · <font color="#9e9e9e">◯</font> missing or old data.<br>'
            "**Trend**: last 4 measurements; slanted arrow and change in cm from ±5 cm.<br>"
            "Levels refer to the local hydrometric zero: not comparable between stations. "
            "Monitored stations are shown from upstream to downstream (candidate order).<br>"
            "_Source: ARPAV, automatic non-validated data, CC BY 4.0. Not a warning service._</small>"
        ),
    },
    "it": {
        "periods": ["Ultime 6 ore", "Ultimo giorno", "Ultima settimana", "Ultimo mese"],
        "table_head": "| Stazione | Livello | Stato | Età (min) | Trend |",
        "h_levels": "Livelli ARPAV (monte → valle)",
        "h_24h": "Ultime 24 ore, stazioni monitorate da monte a valle",
        "h_72h": "Ultime 72 ore, medie orarie dal Recorder",
        "h_legend": "Legenda",
        "h_thresholds": "Stazioni monitorate da monte a valle (con soglie)",
        "period": "Periodo",
        "level": "Livello",
        "hourly_mean": "Media oraria",
        "source": "<small>Fonte: ARPAV, dati automatici non validati, CC BY 4.0. Non è un servizio di allerta.</small>",
        "legend": (
            "<small>**Grafici**: area blu sotto G1, gialla oltre G1, arancione oltre G2, rossa oltre G3; "
            "scala normalizzata con G1 al 60% e G3 al 90% dell'altezza (si allarga se il livello esce); "
            "i buchi sono misure mancanti.<br>"
            '**Stato**: <font color="#2e7d32">⬤</font> sotto G1 · <font color="#fbc02d">⬤</font> G1–G2 · '
            '<font color="#ef6c00">⬤</font> G2–G3 · <font color="#c62828">⬤</font> da G3 · '
            '<font color="#9e9e9e">⬤</font> soglie non pubblicate · <font color="#9e9e9e">◯</font> dato mancante o vecchio.<br>'
            "**Trend**: ultime 4 misure; freccia inclinata e variazione in cm da ±5 cm.<br>"
            "Livelli rispetto allo zero idrometrico locale: non confrontabili tra stazioni. "
            "Stazioni monitorate mostrate da monte a valle (ordine candidato).<br>"
            "_Fonte: ARPAV, dati automatici non validati, CC BY 4.0. Non è un servizio di allerta._</small>"
        ),
    },
}
TEXT = TEXTS["en"]
# label (the position in TEXTS[lang]["periods"]), graph span, grouping of the states,
# hourly Recorder means
PERIODS = [
    # the last 6 hours are drawn from every published sample too: a level that did
    # not change has no state change in the period and would return no point at all
    (0, "6h", SAMPLES_WINDOW, False),
    (1, "24h", SAMPLES, False),
    (2, "7d", {"func": "avg", "duration": "30min", "fill": "null"}, False),
    (3, "30d", None, True),
]


def slug(text: str) -> str:
    """Return the entity id slug Home Assistant derives from a name."""
    out = "".join(c.lower() if c.isalnum() else "_" for c in text)
    while "__" in out:
        out = out.replace("__", "_")
    return out.strip("_")


def chart(station_id, name, thresholds, span="24h", height=260, hourly=False, group_by=PERIODS[1][2], y_axis=True,
          short=False):
    """Return an ApexCharts card for a station."""
    entity = f"sensor.{slug(name)}_{LEVEL_SUFFIX}"

    def series(label, color, opacity, transform=None, main=False, threshold=None):
        s = {"entity": entity, "name": label, "type": "area", "color": color, "opacity": opacity,
             "stroke_width": 2 if main else 0, "curve": "stepline", "fill_raw": "null"}
        if hourly:
            s["statistics"] = {"type": "mean", "period": "hour", "align": "start"}
        elif group_by == SAMPLES:
            # [[iso_ts, value], ...] -> [[ms, value], ...]; a missing attribute draws nothing
            value = f"p[1] >= {threshold} ? p[1] : null" if threshold is not None else "p[1]"
            s["data_generator"] = (f"return (entity.attributes.{SAMPLES} || [])"
                                   f".map((p) => [new Date(p[0]).getTime(), {value}]);")
        elif group_by == SAMPLES_WINDOW:
            # the value valid at the start of the window, the samples inside it and
            # the last value carried to the end: a station that did not change still
            # draws a line
            cut = (f"out.map((p) => [p[0], p[1] !== null && p[1] >= {threshold} ? p[1] : null])"
                   if threshold is not None else "out")
            s["data_generator"] = (
                f"const s = (entity.attributes.{SAMPLES} || []).map((p) => [new Date(p[0]).getTime(), p[1]]); "
                "if (!s.length) return []; const from = start.getTime(); "
                "const before = s.filter((p) => p[0] < from); "
                "const prev = before.length ? before[before.length - 1] : null; "
                "const win = s.filter((p) => p[0] >= from); "
                "const last = win.length ? win[win.length - 1] : prev; "
                "const out = []; if (prev) out.push([from, prev[1]]); win.forEach((p) => out.push(p)); "
                f"if (last) out.push([end.getTime(), last[1]]); return {cut};")
        elif group_by:
            s["group_by"] = group_by
        if main:
            s["float_precision"] = 2  # the table shows two decimals too
        if transform:
            if group_by not in (SAMPLES, SAMPLES_WINDOW):  # the generator already applies the threshold
                s["transform"] = transform
            s["show"] = {"in_header": False, "in_legend": False}
        return s

    all_series = [series(TEXT["hourly_mean"] if hourly else TEXT["level"], COLORS["below"], 0.35, main=True)]
    axis = {"decimals": 2, "show": y_axis}
    apex = {"legend": {"show": False}, "plotOptions": {"area": {"fillTo": "end"}}, "chart": {"height": height},
            # time labels without seconds; subtle continuous grid instead of the dashed white one
            "xaxis": {"labels": {"datetimeFormatter": {
                "year": "yyyy", "month": "MMM yy", "day": "dd MMM", "hour": "HH:mm", "minute": "HH:mm",
                "second": "HH:mm"}}},
            "grid": {"strokeDashArray": 0, "borderColor": "rgba(127, 127, 127, 0.25)"}}
    normalized = hydro.chart_axis(thresholds) if thresholds else None
    if normalized:
        # soft bounds: the scale grows only if the level leaves it
        axis.update(min=f"~{normalized[0]}", max=f"~{normalized[1]}")
        if not hourly:
            for value, key in zip(thresholds, ("g1", "g2", "g3"), strict=True):
                all_series.append(series(f">= {value}", COLORS[key], 0.55,
                                         transform=f"return x !== null && x >= {value} ? x : null;",
                                         threshold=value))
        apex["annotations"] = {"yaxis": [
            {"y": v, "borderColor": COLORS[k], "strokeDashArray": 4,
             "label": {"text": k.upper(), "style": {"background": COLORS[k], "color": "#fff"}, **LABEL_SIDE[k]}}
            for v, k in zip(thresholds, ("g1", "g2", "g3"), strict=True)]}
    else:
        # no ARPAV thresholds: the soft maximum is the chart_max_m of the sensor, if any
        ceiling = CHART_MAX.get(station_id)
        axis.update(min="|-0.5|", max=f"~{ceiling:g}" if ceiling else "|+0.5|")
    title = (SHORT_NAMES.get(station_id) if short else None) or hydro.normalize_name(name.split(" a ", 1)[-1])
    # no update_interval: a card created hidden (period selector, phone/wide
    # layout) would wait for the interval before loading and show N/A; without
    # it the card loads at once and refreshes on every new state of the sensor
    return {"type": "custom:apexcharts-card", "graph_span": span,
            "header": {"show": True, "title": title, "show_states": not hourly},
            "series": all_series, "yaxis": [axis], "apex_config": apex, "card_mod": {"style": CARD_MOD}}


TABLE_TEMPLATE = """{%- set dot = {'below_g1':'#2e7d32','g1_g2':'#fbc02d','g2_g3':'#ef6c00','above_g3':'#c62828'} -%}
{%- set arrow = {'rising':'mdi:arrow-top-right-thick','steady':'mdi:arrow-right-thick','falling':'mdi:arrow-bottom-right-thick'} -%}
TABLE_HEAD
|---|---:|:---:|---:|:---:|
{% for s in states.sensor | selectattr('attributes.source', 'defined') | selectattr('attributes.source', 'eq', 'arpav_hydrometric_station') | selectattr('attributes.display_order', 'defined') | selectattr('attributes.station_id', 'in', STATION_IDS) | sort(attribute='attributes.display_order') -%}
{%- set d = s.attributes.level_change_m -%}
| <small>{{ (s.attributes.station_name or s.name).split(' a ')[-1] }}</small> | <small>{{ '%.2f' | format(s.attributes.level_m) if s.attributes.level_m is number else '—' }}</small> | <font size="4" color="{{ dot.get(s.state, '#9e9e9e') }}">{{ '◯' if s.state in ['stale', 'missing'] else '⬤' }}</font> | {{ s.attributes.age_minutes | round(0) | int if s.attributes.age_minutes is number else '—' }} | {% if s.attributes.trend %}<ha-icon icon="{{ arrow[s.attributes.trend] }}"></ha-icon>{% if s.attributes.trend != 'steady' and d is number %} <small>{{ '%+.0f' | format(d * 100) }}</small>{% endif %}{% else %}—{% endif %} |
{% endfor %}"""


def table(lang):
    """Return the Markdown template of the station table in a language."""
    return (TABLE_TEMPLATE.replace("TABLE_HEAD", TEXTS[lang]["table_head"])
            .replace("STATION_IDS", json.dumps([station[0] for station in STATIONS])))


WIDE = {"condition": "screen", "media_query": "(min-width: 768px)"}
# apexcharts-card keeps the chart as wide as it was first drawn (300 px) inside a narrower
# card and clips the newest data; with min-width 0 the chart follows the card (card-mod)
CARD_MOD = "#graph-wrapper { min-width: 0; }"
NARROW = {"condition": "screen", "media_query": "(max-width: 767px)"}


def chart_rows(span="24h", group_by=PERIODS[1][2], hourly=False, extra=(), y_axis="all"):
    """Charts side by side on wide screens, stacked on phones.

    The conditions sit on the two containers, never on the ApexCharts cards: a
    card with its own ``visibility`` that is hidden when the view loads starts
    its first load, is detached and never draws when it is shown later.
    """
    return [
        {"type": "horizontal-stack", "grid_options": {"columns": "full"}, "visibility": [*extra, WIDE],
         "cards": [chart(i, n, t, span, 260, hourly, group_by, y_axis == "all", short=True) for i, n, t in STATIONS]},
        {"type": "vertical-stack", "grid_options": {"columns": "full"}, "visibility": [*extra, NARROW],
         "cards": [chart(i, n, t, span, 170, hourly, group_by, y_axis != "off") for i, n, t in STATIONS]},
    ]


def recorder_section(y_axis="all"):
    """Hourly Recorder means, including the hours recovered by the archive action."""
    return {"type": "grid", "column_span": 4, "cards": [
        {"type": "heading", "heading": TEXT["h_72h"]},
        *[chart(i, n, t, span="72h", height=190, hourly=True, y_axis=y_axis != "off") for i, n, t in STATIONS],
    ]}


def build_view(lang="en", full=False, y_axis=None):
    """Return the view for a language, basic or full."""
    global LEVEL_SUFFIX, TEXT
    y_axis = y_axis or Y_AXIS
    TEXT = TEXTS[lang]
    period_helper = PERIOD_HELPERS[lang]
    LEVEL_SUFFIX = SUFFIXES[lang]["level"]
    status = SUFFIXES[lang]["status"]
    levels = [{"type": "heading", "heading": TEXT["h_levels"]}, {"type": "markdown", "content": table(lang)}]
    if not full:
        return {
            "title": "Bacchiglione", "path": "bacchiglione", "type": "sections", "max_columns": 4,
            "sections": [
                {"type": "grid", "column_span": 2, "cards": [*levels, {"type": "markdown", "content": TEXT["source"]}]},
                {"type": "grid", "column_span": 4, "cards": [
                    {"type": "heading", "heading": TEXT["h_24h"]},
                    *chart_rows(y_axis=y_axis)]},
                recorder_section(y_axis),
            ],
        }
    charts = []
    for index, span, group_by, hourly in PERIODS:
        charts += chart_rows(span, group_by, hourly,
                             extra=[{"condition": "state", "entity": period_helper, "state": TEXT["periods"][index]}], y_axis=y_axis)
    badges = [
        {"type": "entity", "entity": f"sensor.{slug(n)}_{status}", "name": n.split(" a ", 1)[-1],
         "show_name": True, "show_state": True, "icon": "mdi:alert", "color": color,
         "visibility": [{"condition": "state", "entity": f"sensor.{slug(n)}_{status}", "state": band}]}
        for _, n, t in STATIONS if t
        for band, color in (("g1_g2", "amber"), ("g2_g3", "orange"), ("above_g3", "red"))
    ]
    return {
        "title": "Bacchiglione", "path": "bacchiglione", "type": "sections", "max_columns": 4, "badges": badges,
        "sections": [
            {"type": "grid", "column_span": 2, "cards": levels},
            {"type": "grid", "column_span": 2, "cards": [
                {"type": "heading", "heading": TEXT["h_legend"], "heading_style": "subtitle"},
                {"type": "markdown", "content": TEXT["legend"]}]},
            {"type": "grid", "column_span": 4, "cards": [
                {"type": "heading", "heading": TEXT["h_thresholds"]},
                {"type": "tile", "entity": period_helper, "name": TEXT["period"], "hide_state": True,
                 "features": [{"type": "select-options"}], "features_position": "inline",
                 "grid_options": {"columns": 12}},
                *charts]},
            recorder_section(y_axis),
        ],
    }


def parse_chart_max(text: str) -> dict[str, float]:
    """Parse ``ID=m,ID=m`` (the chart_max_m of stations without thresholds)."""
    parsed = hydro.parse_axis_ceilings(text)
    if parsed is None:
        raise SystemExit(f"--chart-max: use ID=metres, between 0 and {hydro.MAX_AXIS_CEILING_M:g}: {text!r}")
    return parsed


def option(flag: str, choices: tuple[str, ...] | None = None, default: str | None = None) -> str | None:
    """Return the value that follows ``flag`` on the command line, or stop with a usage message."""
    if flag not in sys.argv:
        return default
    index = sys.argv.index(flag) + 1
    value = sys.argv[index] if index < len(sys.argv) else None
    if value is None or value.startswith("--"):
        raise SystemExit(f"{flag}: a value is required" + (f" ({'|'.join(choices)})" if choices else ""))
    if choices and value not in choices:
        raise SystemExit(f"{flag}: use one of {', '.join(choices)}: {value!r}")
    return value


if __name__ == "__main__":
    Y_AXIS = option("--y-axis", Y_AXIS_MODES, Y_AXIS)
    if "--chart-max" in sys.argv:
        CHART_MAX = parse_chart_max(option("--chart-max"))
    lang = option("--lang", tuple(SUFFIXES), "en")
    view = build_view(lang, "--full" in sys.argv)
    header = ("# Generated by examples/generate_hydro_dashboard.py " + " ".join(sys.argv[1:])).rstrip() + "\n"
    try:
        import yaml
        sys.stdout.write(header + yaml.safe_dump(view, allow_unicode=True, sort_keys=False, width=200))
    except ImportError:  # JSON is valid YAML
        sys.stdout.write(header + json.dumps(view, ensure_ascii=False, indent=2))
