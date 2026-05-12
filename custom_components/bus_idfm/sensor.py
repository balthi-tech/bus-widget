"""Capteur temps réel pour les bus IDFM via l'API PRIM SIRI."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.components.sensor import PLATFORM_SCHEMA, SensorEntity
from homeassistant.const import CONF_API_KEY, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import (
    CONF_LINE_REF,
    CONF_MAX_DEPARTURES,
    CONF_STOP_ID,
    CONF_STOPS,
    DEFAULT_MAX_DEPARTURES,
    DEFAULT_SCAN_INTERVAL,
    PRIM_STOP_MONITORING_URL,
)

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=DEFAULT_SCAN_INTERVAL)

_STOP_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_STOP_ID): cv.string,
        vol.Optional(CONF_LINE_REF): cv.string,
        vol.Optional(CONF_NAME): cv.string,
        vol.Optional(CONF_MAX_DEPARTURES, default=DEFAULT_MAX_DEPARTURES): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=10)
        ),
    }
)

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_API_KEY): cv.string,
        vol.Required(CONF_STOPS): vol.All(cv.ensure_list, [_STOP_SCHEMA]),
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Initialise les capteurs bus IDFM."""
    api_key = config[CONF_API_KEY]
    session = async_get_clientsession(hass)

    entities = [
        IdfmBusSensor(
            session=session,
            api_key=api_key,
            stop_id=stop[CONF_STOP_ID],
            line_ref=stop.get(CONF_LINE_REF),
            name=stop.get(CONF_NAME, f"Bus {stop[CONF_STOP_ID]}"),
            max_departures=stop.get(CONF_MAX_DEPARTURES, DEFAULT_MAX_DEPARTURES),
        )
        for stop in config[CONF_STOPS]
    ]

    async_add_entities(entities, update_before_add=True)


class IdfmBusSensor(SensorEntity):
    """Capteur exposant les prochains départs d'une ligne à un arrêt donné."""

    _attr_icon = "mdi:bus"
    _attr_native_unit_of_measurement = "min"

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        stop_id: str,
        line_ref: str | None,
        name: str,
        max_departures: int,
    ) -> None:
        self._session = session
        self._api_key = api_key
        self._stop_id = stop_id
        self._line_ref = line_ref
        self._attr_name = name
        self._max_departures = max_departures
        self._attr_unique_id = f"idfm_bus_{stop_id}_{line_ref or 'all'}"
        self._departures: list[dict[str, Any]] = []

    @property
    def native_value(self) -> int | None:
        """Minutes avant le prochain passage."""
        if self._departures:
            return self._departures[0]["minutes"]
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "departures": self._departures,
            "stop_id": self._stop_id,
            "line_ref": self._line_ref,
        }

    async def async_update(self) -> None:
        """Interroge l'API PRIM pour les prochains passages."""
        params: dict[str, str] = {"MonitoringRef": self._stop_id}
        if self._line_ref:
            params["LineRef"] = self._line_ref

        try:
            async with self._session.get(
                PRIM_STOP_MONITORING_URL,
                params=params,
                headers={"apiKey": self._api_key},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    _LOGGER.error("Erreur API PRIM: HTTP %s", resp.status)
                    return
                data = await resp.json(content_type=None)
        except aiohttp.ClientError as exc:
            _LOGGER.error("Impossible de joindre l'API PRIM: %s", exc)
            return

        self._departures = self._parse_departures(data)

    def _parse_departures(self, data: dict) -> list[dict[str, Any]]:
        """Extrait les prochains passages depuis la réponse SIRI JSON."""
        departures: list[dict[str, Any]] = []

        try:
            deliveries = data["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"]
            for delivery in deliveries:
                for visit in delivery.get("MonitoredStopVisit", []):
                    journey = visit.get("MonitoredVehicleJourney", {})
                    call = journey.get("MonitoredCall", {})

                    is_realtime = "ExpectedDepartureTime" in call
                    dep_time_str = call.get("ExpectedDepartureTime") or call.get(
                        "AimedDepartureTime"
                    )
                    if not dep_time_str:
                        continue

                    dep_time = datetime.fromisoformat(dep_time_str)
                    now = datetime.now(dep_time.tzinfo)
                    minutes = int((dep_time - now).total_seconds() / 60)

                    if minutes < -1:
                        continue

                    line_names = journey.get("PublishedLineName", [])
                    line = line_names[0].get("value", "") if line_names else ""

                    dest_names = journey.get("DestinationName", [])
                    destination = dest_names[0].get("value", "") if dest_names else ""

                    departures.append(
                        {
                            "line": line,
                            "destination": destination,
                            "minutes": max(0, minutes),
                            "time": dep_time.strftime("%H:%M"),
                            "status": call.get("DepartureStatus", "onTime"),
                            "realtime": is_realtime,
                        }
                    )
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            _LOGGER.error("Erreur de parsing de la réponse PRIM: %s", exc)

        return sorted(departures, key=lambda x: x["minutes"])[: self._max_departures]
