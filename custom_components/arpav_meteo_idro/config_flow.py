"""Config flow to configure Arpa Veneto Weather component."""
import logging

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import entity_registry as er, selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import (
    DOMAIN,
    API_BASE,
    CONF_EXPOSE_FORECAST_JSON,
    CONF_EXPOSE_FORECAST_RAW,
    CONF_EXPOSE_SENSORS_RAW,
    CONF_INFER_CONDITION,
    CONF_INFER_CONDITION_FROM_SENSORS_WITH_CUSTOM_THRESHOLDS as CUSTOM_THRESHOLDS,
    CONF_INFER_CONDITION_FROM_SENSORS,
    CONF_INFER_CONDITION_DISABLED,
    CONF_INFER_CONDITION_DAY_CLEAR_THRESHOLD as DAY_CLEAR_THRESHOLD,
    CONF_INFER_CONDITION_DAY_CLEAR_THRESHOLD_DEFAULT as DAY_CLEAR_THRESHOLD_DEFAULT,
    CONF_INFER_CONDITION_DAY_PARTLY_THRESHOLD as DAY_PARTLY_THRESHOLD,
    CONF_INFER_CONDITION_DAY_PARTLY_THRESHOLD_DEFAULT as DAY_PARTLY_THRESHOLD_DEFAULT,
    CONF_INFER_CONDITION_NIGHT_CLEAR_THRESHOLD as NIGHT_CLEAR_THRESHOLD,
    CONF_INFER_CONDITION_NIGHT_CLEAR_THRESHOLD_DEFAULT as NIGHT_CLEAR_THRESHOLD_DEFAULT,
    CONF_INFER_CONDITION_NIGHT_PARTLY_THRESHOLD as NIGHT_PARTLY_THRESHOLD,
    CONF_INFER_CONDITION_NIGHT_PARTLY_THRESHOLD_DEFAULT as NIGHT_PARTLY_THRESHOLD_DEFAULT,
    CONF_AIR_QUALITY,
    CONF_PM10_STATION,
    CONF_PM25_STATION,
    CONF_OZONE_STATION,
    CONF_DAY_CONDITION,
    CONF_DAY_CONDITION_RADIATION,
    CONF_DAY_CONDITION_RADIATION_OR_METAR,
    CONF_DAY_CONDITION_METAR,
    CONF_DAY_CONDITION_FORECAST,
    CONF_DAY_CONDITION_UNKNOWN,
    CONF_NIGHT_CONDITION,
    CONF_NIGHT_CONDITION_BRIGHTNESS_OR_FORECAST,
    CONF_NIGHT_CONDITION_BRIGHTNESS,
    CONF_NIGHT_CONDITION_METAR,
    CONF_NIGHT_CONDITION_FORECAST,
    CONF_NIGHT_CONDITION_UNKNOWN,
    CONF_OBSERVATIONS,
    CONF_METAR_STATION,
    CONF_METAR_FILL_MISSING,
    CONF_ARCHIVE_BRIGHTNESS,
    CONF_ENTRY_TYPE,
    ENTRY_TYPE_HYDRO,
    ENTRY_TYPE_WEATHER,
    SENSOR_TYPES,
)
from . import hydro, metar
from .hydro_config_flow import HydroConfigFlowMixin, HydroOptionsFlowHandler
from .coordinator import haversine
from .http_limits import ARPAV_API_ORIGINS, get_within_origins, read_json_limited

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

async def fetch_zone_names(hass):
    """Fetch human-readable names for each zonaid."""
    session = async_get_clientsession(hass)
    async with get_within_origins(
        session, f"{API_BASE}/bollettini_meteo_simboli_en", ARPAV_API_ORIGINS, timeout=REQUEST_TIMEOUT
    ) as response:
        response.raise_for_status()
        json_data = await read_json_limited(response)
        data = json_data.get("data", [])

        # Map each zonaid to the first matching zona (zone name)
        zone_id_to_name = {}
        for entry in data:
            zonaid = entry["zonaid"]
            if zonaid not in zone_id_to_name:
                zone_id_to_name[zonaid] = entry["zona"]

        return dict(sorted(zone_id_to_name.items(), key=lambda item: item[1]))

async def fetch_zones(hass):
    """Fetch the list of comuni and their corresponding data."""
    session = async_get_clientsession(hass)
    async with get_within_origins(
        session, f"{API_BASE}/meteo_comuni", ARPAV_API_ORIGINS, timeout=REQUEST_TIMEOUT
    ) as response:
        response.raise_for_status()
        json_data = await read_json_limited(response)
        data = json_data.get("data", [])

        # Map comune names to their IDs and zonaid
        comune_id_to_name = {entry["id"]: f"{entry['comune']} ({entry['provincia'].title()})"
                             for entry in sorted(data, key=lambda x: x["comune"])}
        comuneid_to_zonaid = {entry["id"]: entry["zonaid"] for entry in data}
        zone_id_to_name = {
            entry["zonaid"]: f"Zona {entry['zonaid']}" for entry in data
        }  # Placeholder for readable zone names

        return comune_id_to_name, comuneid_to_zonaid, zone_id_to_name


async def fetch_stations(hass):
    """Fetch the list of stations and their codes."""
    session = async_get_clientsession(hass)
    async with get_within_origins(
        session, f"{API_BASE}/meteo_meteogrammi?rete=MGRAMMI&coordcd=18&orario=0", ARPAV_API_ORIGINS,
        timeout=REQUEST_TIMEOUT,
    ) as response:
        response.raise_for_status()
        json_data = await read_json_limited(response)
        # Access the "data" key which contains the list of stations
        data = json_data.get("data", [])
        sorted_stations = sorted(data, key=lambda x: x["nome_stazione"])
        id_to_name = {
            entry["codseqst"]: f"{entry['nome_stazione']} ({entry['provincia'].title()})" for entry in sorted_stations
        }
        stations = {item["codseqst"]: item for item in sorted_stations}

        return id_to_name, stations

def _station_label(station_id, id_to_name, stations):
    """Return the name shown for a station: the province is added once, never repeated.

    ARPAV sometimes already writes the province in the station name
    ("Concadirame (Rovigo)"): in that case the name is shown as it is. Only the
    label changes; the stored station name is still ``id_to_name[station_id]``.
    """
    station = stations.get(station_id) or {}
    name = station.get("nome_stazione")
    province = station.get("provincia")
    if not name or not province:
        return id_to_name[station_id]
    province = province.title()
    if f"({province})".casefold() in name.casefold():
        return name
    return f"{name} ({province})"


def _station_km(station, home_latitude, home_longitude):
    """Return the distance in km from home to a station, or None when unknown."""
    try:
        latitude = float(station.get("latitudine"))
        longitude = float(station.get("longitudine"))
    except (TypeError, ValueError):
        return None
    if not hydro.has_home_position(latitude, longitude):
        return None
    return hydro.haversine(home_latitude, home_longitude, latitude, longitude)


def station_options(id_to_name, stations, home_latitude, home_longitude):
    """Return the weather station choices, nearest to home first, with the distance.

    Without a usable home position the list keeps the alphabetical order of
    ``id_to_name`` and shows no distance; stations without coordinates come last.
    Ties keep the alphabetical order. The home position and the distances are only
    used here: never logged, never stored.
    """
    has_home = hydro.has_home_position(home_latitude, home_longitude)
    rows = []
    for position, station_id in enumerate(id_to_name):
        label = _station_label(station_id, id_to_name, stations)
        km = (
            _station_km(stations.get(station_id) or {}, home_latitude, home_longitude)
            if has_home else None
        )
        rows.append((station_id, label, km, position))
    if has_home:
        rows.sort(key=lambda row: (row[2] is None, row[2] or 0.0, row[3]))
    return [
        selector.SelectOptionDict(
            value=str(station_id), label=label if km is None else f"{label} – {km:.0f} km")
        for station_id, label, km, _ in rows
    ]


async def fetch_stations_air(hass, cod_parametro):
    """Fetch the list of Ozone stations and their codes."""
    session = async_get_clientsession(hass)
    async with get_within_origins(
        session, f"{API_BASE}/aria_elenco_stazioni?cod_parametro={cod_parametro}", ARPAV_API_ORIGINS,
        timeout=REQUEST_TIMEOUT,
    ) as response:
        response.raise_for_status()
        json_data = await read_json_limited(response)
        # Access the "data" key which contains the list of stations
        data = json_data.get("data", [])
        sorted_stations = sorted(data, key=lambda x: x["RETE"] + x["NOME_STAZIONE"])
        id_to_name = {
            entry["CODSEQST"]: f"{entry['NOME_STAZIONE']} - {entry['RETE']}" for entry in sorted_stations
        }
        stations = {item["CODSEQST"]: item for item in sorted_stations}

        return id_to_name, stations


# the states in which an entry is not running and has no update listener to reload it
_IDLE_STATES = (
    ConfigEntryState.NOT_LOADED,
    ConfigEntryState.SETUP_RETRY,
    ConfigEntryState.SETUP_ERROR,
    ConfigEntryState.MIGRATION_ERROR,
    ConfigEntryState.FAILED_UNLOAD,
)


def async_migrate_entity_unique_ids(hass, entry, old, new):
    """Move the entities of a weather entry to the unique IDs of its new station.

    ``old`` and ``new`` are ``(comune_id, station_id)`` pairs. The unique IDs of the
    sensors (``arpav_{type}_{station}``) and of the weather entity
    (``weather.arpav_{comune}_{station}``) are renamed in the entity registry, so the
    ``entity_id`` values, and with them dashboards, automations and history, are kept.
    An ID already taken by another entity is left alone: the entity is then created
    again on the reload instead of overwriting the other one.
    """
    old_comune, old_station = old
    new_comune, new_station = new
    mapping = {
        ("sensor", f"arpav_{sensor_type}_{old_station}"): f"arpav_{sensor_type}_{new_station}"
        for sensor_type in SENSOR_TYPES
    }
    mapping[("weather", f"weather.arpav_{old_comune}_{old_station}")] = (
        f"weather.arpav_{new_comune}_{new_station}"
    )
    registry = er.async_get(hass)
    for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
        new_unique_id = mapping.get((registered.domain, registered.unique_id))
        if new_unique_id is None or new_unique_id == registered.unique_id:
            continue
        if registry.async_get_entity_id(registered.domain, DOMAIN, new_unique_id):
            _LOGGER.debug("Not renaming %s: the new unique ID is already in use", registered.entity_id)
            continue
        registry.async_update_entity(registered.entity_id, new_unique_id=new_unique_id)


class ArpaVenetoWeatherConfigFlow(HydroConfigFlowMixin, config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ARPA Veneto Weather."""

    VERSION = 1
    # 1.2 (0.16.0): the manual station order was dropped. Only the minor version
    # moves, so Home Assistant still loads the entry after a downgrade to 0.15.5.
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Implement OptionsFlow."""
        if config_entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_HYDRO:
            return HydroOptionsFlowHandler()
        return ArpaVenetoWeatherOptionsFlowHandler()

    async def async_step_user(self, user_input=None):
        """Choose what to configure: a weather location or hydrometric stations."""
        return self.async_show_menu(step_id="user", menu_options=[ENTRY_TYPE_WEATHER, ENTRY_TYPE_HYDRO])

    async def async_step_weather(self, user_input=None):
        """Handle the first step of a weather location: comune selection."""
        try:
            return await self._async_step_weather(user_input)
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            # ARPAV unreachable or an unexpected answer: abort cleanly, nothing is created
            _LOGGER.warning("Unable to read the ARPAV lists: %s", err)
            return self.async_abort(reason="cannot_connect")

    async def _async_step_weather(self, user_input=None):
        """Handle the first step of a weather location: comune selection."""
        if user_input is not None:
            # Save the selected comune ID and move to zone selection
            self.selected_comune_id = user_input["comune_id"]
            self.selected_comune_name = self.comune_id_to_name[self.selected_comune_id]
            self.zone_id_to_name = await fetch_zone_names(self.hass)
            return await self.async_step_zone()

        # Fetch zone data
        self.comune_id_to_name, _, _ = await fetch_zones(self.hass)

        schema = vol.Schema(
            {vol.Required("comune_id", default=self._current("comune_id", self.comune_id_to_name)):
             vol.In(self.comune_id_to_name)}
        )

        return self.async_show_form(step_id=self._step_id("weather"), data_schema=schema)

    async def async_step_zone(self, user_input=None):
        """Handle the zone selection step."""
        try:
            return await self._async_step_zone(user_input)
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            # ARPAV unreachable or an unexpected answer: abort cleanly, nothing is created
            _LOGGER.warning("Unable to read the ARPAV lists: %s", err)
            return self.async_abort(reason="cannot_connect")

    async def _async_step_zone(self, user_input=None):
        """Handle the zone selection step."""
        if user_input is not None:
            # Save the selected zone
            self.selected_comune_id = user_input["comune_id"]
            self.selected_zone_id = user_input["zone_id"]
            self.selected_zone_name = self.zone_id_to_name[self.selected_zone_id]
            # the municipality can be changed again on this step
            self.selected_comune_name = self.comune_id_to_name[self.selected_comune_id]

            # Proceed to station selection
            return await self.async_step_station()

        # Fetch all available zones
        _, id_to_zonaid, _ = await fetch_zones(self.hass)

        # Map comune_id to preselected zonaid
        preselected_zonaid = id_to_zonaid[self.selected_comune_id]
        if self.selected_comune_id == self._current("comune_id", self.comune_id_to_name):
            # reconfiguring without changing the municipality: keep the zone in use
            preselected_zonaid = self._current("zone_id", self.zone_id_to_name, preselected_zonaid)

        # Prepopulate the dropdowns
        schema = vol.Schema(
            {
                vol.Required("comune_id", default=self.selected_comune_id): vol.In(
                    self.comune_id_to_name
                ),
                vol.Required("zone_id", default=preselected_zonaid): vol.In(
                    self.zone_id_to_name
                ),
            }
        )

        return self.async_show_form(
            step_id=self._step_id("zone"),
            data_schema=schema,
            description_placeholders={
                "selected_comune": self.comune_id_to_name[self.selected_comune_id],
            },
        )

    async def async_step_station(self, user_input=None):
        """Handle the station selection step."""
        try:
            return await self._async_step_station(user_input)
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            # ARPAV unreachable or an unexpected answer: abort cleanly, nothing is created
            _LOGGER.warning("Unable to read the ARPAV lists: %s", err)
            return self.async_abort(reason="cannot_connect")

    async def _async_step_station(self, user_input=None):
        """Handle the station selection step."""
        if user_input is not None:
            # Save the selected station
            # the selector submits a string, the ARPAV ``codseqst`` keys are integers:
            # recover the original key so the entry stores it exactly as before
            key_by_text = {str(key): key for key in self.station_id_to_name}
            self.selected_station_id = key_by_text[user_input["station_id"]]
            self.selected_station_name = self.station_id_to_name[self.selected_station_id]
            unique_id = f"{self.selected_zone_id}_{self.selected_station_id}"

            if self._reconfiguring:
                entry = self._get_reconfigure_entry()
                owner = next((other for other in self._async_current_entries(include_ignore=True)
                              if other.unique_id == unique_id and other.entry_id != entry.entry_id), None)
                if owner is not None:
                    return self.async_abort(reason="already_configured")
            else:
                # the same weather station must not be configured twice for the same zone
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

            # a station feeds the sensors of one entry only: their unique IDs would collide
            if self._station_in_use(self.selected_station_id):
                return self._show_station_form({"base": "station_in_use"})

            station = self.stations.get(self.selected_station_id)
            title = f"{self.selected_comune_name} / Stazione di {self.selected_station_name} "
            data = {
                "comune_id": self.selected_comune_id,
                "comune_name": self.selected_comune_name,
                "zone_id": self.selected_zone_id,
                "zone_name": self.selected_zone_name,
                "station_id": self.selected_station_id,
                "station_name": self.selected_station_name,
                "station_latitude": station.get("latitudine"),
                "station_longitude": station.get("longitudine"),
            }
            if self._reconfiguring:
                return self._apply_reconfigure(entry, unique_id, title, data)

            # Create the final entry
            return self.async_create_entry(title=title, data=data)

        # Fetch all stations
        self.station_id_to_name, self.stations = await fetch_stations(self.hass)
        return self._show_station_form()

    def _show_station_form(self, errors=None):
        """Show the station choice: nearest to home first, the distance in the label."""
        options = station_options(
            self.station_id_to_name,
            self.stations,
            self.hass.config.latitude,
            self.hass.config.longitude,
        )
        current = self._current("station_id", {option["value"]: None for option in options})
        # nothing is preselected on a new entry; a reconfiguration starts from the current station
        schema = vol.Schema(
            {
                vol.Required("station_id", default=current): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=options,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id=self._step_id("station"),
            data_schema=schema,
            errors=errors,
        )

    # --- reconfiguration of a weather entry --------------------------------------------

    @property
    def _reconfiguring(self):
        """Return True while the flow changes an existing entry."""
        return self.source == config_entries.SOURCE_RECONFIGURE

    def _step_id(self, step):
        """Return the step shown: reconfiguring has steps of its own for the translations."""
        if not self._reconfiguring:
            return step
        return {"weather": "reconfigure"}.get(step, f"reconfigure_{step}")

    def _current(self, key, choices, fallback=vol.UNDEFINED):
        """Return the value of the entry being reconfigured, when it is still a choice."""
        if not self._reconfiguring:
            return fallback
        value = self._get_reconfigure_entry().data.get(key)
        # the selectors submit strings: match the stored value, whatever its type
        by_text = {str(choice): choice for choice in choices}
        found = by_text.get(str(value))
        if found is None:
            return fallback
        return str(found) if key == "station_id" else found

    def _station_in_use(self, station_id):
        """Return True when another weather entry already uses the station."""
        own = None
        if self._reconfiguring:
            entry = self._get_reconfigure_entry()
            if str(entry.data.get("station_id")) == str(station_id):
                # the station the entry already has: an entry that shared it before this
                # rule existed can still change its municipality or zone
                return False
            own = entry.entry_id
        return any(
            str(other.data.get("station_id")) == str(station_id)
            for other in self._async_current_entries(include_ignore=False)
            if other.entry_id != own and other.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_HYDRO
        )

    async def async_step_reconfigure(self, user_input=None):
        """Change the municipality, zone or station of an entry without deleting it."""
        if self._get_reconfigure_entry().data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_HYDRO:
            return self.async_abort(reason="reconfigure_not_supported")
        return await self.async_step_weather(user_input)

    async def async_step_reconfigure_zone(self, user_input=None):
        """Second step of the reconfiguration: the zone."""
        return await self.async_step_zone(user_input)

    async def async_step_reconfigure_station(self, user_input=None):
        """Last step of the reconfiguration: the station."""
        return await self.async_step_station(user_input)

    def _apply_reconfigure(self, entry, unique_id, title, data):
        """Save the new location, keeping the entities (and so their history and users)."""
        async_migrate_entity_unique_ids(
            self.hass, entry,
            (entry.data.get("comune_id"), entry.data.get("station_id")),
            (data["comune_id"], data["station_id"]),
        )
        # the entry reloads from its own update listener (the options listener), once, and
        # only when something changed: async_update_reload_and_abort would reload it twice
        # an entry that is not running (for instance waiting to retry a silent station) has
        # no listener: it is set up again explicitly. The state is read before the update,
        # because the listener starts unloading the entry as soon as it is called.
        idle = entry.state in _IDLE_STATES and entry.disabled_by is None
        changed = self.hass.config_entries.async_update_entry(
            entry, unique_id=unique_id, title=title, data={**entry.data, **data})
        if changed and idle:
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason="reconfigure_successful")


class ArpaVenetoWeatherOptionsFlowHandler(config_entries.OptionsFlow):
    """Reconfigure integration options.

    Available options are:
        * update interval.
        * enable internal forecast JSON attribute
        * enable raw forecast JSON attribute
    """

    @property
    def config_entry(self):
        """Return the config entry."""
        return self.hass.config_entries.async_get_entry(self.handler)

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        try:
            return await self._async_step_init(user_input)
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            # ARPAV unreachable or an unexpected answer: abort cleanly, nothing is created
            _LOGGER.warning("Unable to read the ARPAV lists: %s", err)
            return self.async_abort(reason="cannot_connect")

    async def _async_step_init(self, user_input=None):
        """Manage the options."""

        if user_input is not None:
            # store data in the flow instance
            self._stored_data = dict(user_input)

            if user_input.get(CONF_INFER_CONDITION) == CUSTOM_THRESHOLDS:
                return await self.async_step_thresholds()

            latitude = self.config_entry.data.get("station_latitude")
            longitude = self.config_entry.data.get("station_longitude")
            # backward compatibility: enrich existing config injecting coordinates if missing
            if latitude is None or longitude is None:
                # Fetch all stations
                _, stations = await fetch_stations(self.hass)
                station_id = self.config_entry.data.get("station_id")
                new_data = {**self.config_entry.data,
                            "station_latitude": stations.get(station_id).get("latitudine"),
                            "station_longitude": stations.get(station_id).get("longitudine")
                            }
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data=new_data,
                    options=self.config_entry.options,
                )

            return self.async_create_entry(title="Configure options", data=user_input)

        # Fetch air quality stations
        ozone_stations_response = fetch_stations_air(self.hass, "7")  # Ozone parameter code
        pm10_stations_response = fetch_stations_air(self.hass, "25")  # PM10 parameter code
        pm25_stations_response = fetch_stations_air(self.hass, "39")  # PM2.5 parameter code
        self.ozone_stations, _ = await ozone_stations_response
        self.pm10_stations, _ = await pm10_stations_response
        self.pm25_stations, _ = await pm25_stations_response

        # Fetch the aerodromes issuing METAR around the station
        self.metar_stations = await self._async_metar_stations()
        configured_metar = self.config_entry.options.get(
            CONF_OBSERVATIONS, {}).get(CONF_METAR_STATION) or "None"
        if configured_metar != "None" and configured_metar not in self.metar_stations:
            # keep the current choice selectable even if the list is unavailable
            self.metar_stations = {configured_metar: configured_metar} | self.metar_stations

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_EXPOSE_FORECAST_JSON,
                        default=self.config_entry.options.get(
                            CONF_EXPOSE_FORECAST_JSON) or False
                    ): bool,
                    vol.Optional(
                        CONF_EXPOSE_FORECAST_RAW,
                        default=self.config_entry.options.get(
                            CONF_EXPOSE_FORECAST_RAW) or False
                    ): bool,
                    vol.Optional(
                        CONF_EXPOSE_SENSORS_RAW,
                        default=self.config_entry.options.get(
                            CONF_EXPOSE_SENSORS_RAW) or False
                    ): bool,
                    vol.Optional(
                        CONF_INFER_CONDITION,
                        default=self.config_entry.options.get(
                            CONF_INFER_CONDITION) or CONF_INFER_CONDITION_FROM_SENSORS
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                CONF_INFER_CONDITION_FROM_SENSORS,
                                CUSTOM_THRESHOLDS,
                                CONF_INFER_CONDITION_DISABLED,
                            ],
                            mode=selector.SelectSelectorMode.LIST,
                            translation_key=CONF_INFER_CONDITION
                        ),
                    ),
                    vol.Optional(
                        CONF_ARCHIVE_BRIGHTNESS,
                        default=self.config_entry.options.get(
                            CONF_ARCHIVE_BRIGHTNESS) or False
                    ): bool,
                    vol.Optional(
                        CONF_DAY_CONDITION,
                        default=self.config_entry.options.get(
                            CONF_DAY_CONDITION) or CONF_DAY_CONDITION_RADIATION
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                CONF_DAY_CONDITION_RADIATION,
                                CONF_DAY_CONDITION_RADIATION_OR_METAR,
                                CONF_DAY_CONDITION_METAR,
                                CONF_DAY_CONDITION_FORECAST,
                                CONF_DAY_CONDITION_UNKNOWN,
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            translation_key=CONF_DAY_CONDITION
                        ),
                    ),
                    vol.Optional(
                        CONF_NIGHT_CONDITION,
                        default=self.config_entry.options.get(
                            CONF_NIGHT_CONDITION) or CONF_NIGHT_CONDITION_BRIGHTNESS_OR_FORECAST
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                CONF_NIGHT_CONDITION_BRIGHTNESS_OR_FORECAST,
                                CONF_NIGHT_CONDITION_BRIGHTNESS,
                                CONF_NIGHT_CONDITION_METAR,
                                CONF_NIGHT_CONDITION_FORECAST,
                                CONF_NIGHT_CONDITION_UNKNOWN,
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            translation_key=CONF_NIGHT_CONDITION
                        ),
                    ),
                    vol.Required(CONF_OBSERVATIONS): section(
                        # the aerodromes are listed nearest first, with their distance:
                        # a far away one describes the local sky poorly
                        vol.Schema(
                            {
                                vol.Optional(
                                    CONF_METAR_STATION,
                                    default=configured_metar
                                ): vol.In({"None": "-"} | self.metar_stations),
                                vol.Optional(
                                    CONF_METAR_FILL_MISSING,
                                    default=self.config_entry.options.get(
                                        CONF_OBSERVATIONS, {}).get(CONF_METAR_FILL_MISSING, True)
                                ): bool,
                            }
                        ),
                        {"collapsed": True}
                    ),
                    vol.Required(CONF_AIR_QUALITY): section(
                        # for air stations, populate the list with fetched stations plus a "None" option
                        # also set the default value from existing config or "None" if not set
                        vol.Schema(
                            {
                                vol.Optional(
                                    CONF_PM10_STATION,
                                    default=self.config_entry.options.get(CONF_AIR_QUALITY, {}).get(
                                        CONF_PM10_STATION) or "None"
                                ): vol.In({"None": "-"} | self.pm10_stations),
                                vol.Optional(
                                    CONF_PM25_STATION,
                                    default=self.config_entry.options.get(CONF_AIR_QUALITY, {}).get(
                                        CONF_PM25_STATION) or "None"
                                ): vol.In({"None": "-"} | self.pm25_stations),
                                vol.Optional(
                                    CONF_OZONE_STATION,
                                    default=self.config_entry.options.get(CONF_AIR_QUALITY, {}).get(
                                        CONF_OZONE_STATION) or "None"
                                ): vol.In({"None": "-"} | self.ozone_stations)
                            }
                        ),
                        {"collapsed": True}
                    )
                }
            )
        )

    async def _async_station_coordinates(self):
        """Return the coordinates of the configured station, fetching them if needed."""

        latitude = self.config_entry.data.get("station_latitude")
        longitude = self.config_entry.data.get("station_longitude")
        if latitude is not None and longitude is not None:
            return latitude, longitude

        # entries created before the coordinates were stored
        _, stations = await fetch_stations(self.hass)
        station = stations.get(self.config_entry.data.get("station_id")) or {}

        return station.get("latitudine"), station.get("longitudine")

    async def _async_metar_stations(self):
        """Return the aerodromes issuing METAR near the station, nearest first."""

        latitude, longitude = await self._async_station_coordinates()
        if latitude is None or longitude is None:
            return {}

        try:
            latitude = float(latitude)
            longitude = float(longitude)
            stations = await metar.async_fetch_stations(
                self.hass,
                latitude,
                longitude,
                lambda lat, lon: haversine(lat, lon, latitude, longitude),
            )
        except (aiohttp.ClientError, TimeoutError, TypeError, ValueError) as err:
            # an optional source must not prevent the options from being edited
            _LOGGER.warning("Unable to list the nearby METAR aerodromes: %s", err)
            return {}

        return {station.icao: station.label for station in stations}

    async def async_step_thresholds(self, user_input=None):
        """Manage the thresholds options."""
        if user_input is not None:
            # Merge thresholds + step1 options
            self._stored_data.update(user_input)
            return self.async_create_entry(title="", data=self._stored_data)

        conf = self.config_entry.options
        return self.async_show_form(
            step_id="thresholds",
            data_schema=vol.Schema({
                vol.Optional(DAY_CLEAR_THRESHOLD,
                             default=conf.get(DAY_CLEAR_THRESHOLD, DAY_CLEAR_THRESHOLD_DEFAULT)
                             ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=1, step=0.01, mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(DAY_PARTLY_THRESHOLD,
                             default=conf.get(DAY_PARTLY_THRESHOLD, DAY_PARTLY_THRESHOLD_DEFAULT)
                             ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=1, step=0.01, mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(NIGHT_CLEAR_THRESHOLD,
                             default=conf.get(NIGHT_CLEAR_THRESHOLD, NIGHT_CLEAR_THRESHOLD_DEFAULT)
                             ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=50, step=0.5, mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(NIGHT_PARTLY_THRESHOLD,
                             default=conf.get(NIGHT_PARTLY_THRESHOLD,
                                              NIGHT_PARTLY_THRESHOLD_DEFAULT)
                             ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0, max=50, step=0.5, mode=selector.NumberSelectorMode.BOX)
                )
            })
        )
