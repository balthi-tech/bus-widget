"""Constants for the IDFM Bus integration."""

DOMAIN = "bus_idfm"

PRIM_STOP_MONITORING_URL = (
    "https://prim.iledefrance-mobilites.fr/marketplace/stop-monitoring"
)

CONF_STOPS = "stops"
CONF_STOP_ID = "stop_id"
CONF_LINE_REF = "line_ref"
CONF_MAX_DEPARTURES = "max_departures"

DEFAULT_MAX_DEPARTURES = 4
DEFAULT_SCAN_INTERVAL = 60  # seconds
