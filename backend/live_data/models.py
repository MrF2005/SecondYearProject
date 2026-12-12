"""
Normalized data models for all feed types.

Uses dataclasses with __slots__ for memory efficiency under high throughput.
All timestamps are Unix milliseconds (as per the source feeds).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Bus
# ---------------------------------------------------------------------------
@dataclass
class BusPosition:
    """A single live bus vehicle position from SIRI-VM."""
    operator_noc: str
    vehicle_ref: str
    line_ref: str
    direction_ref: str
    published_line_name: str
    destination_name: str
    origin_name: str
    latitude: float
    longitude: float
    bearing: Optional[float] = None
    recorded_at: Optional[int] = None     # Unix ms
    valid_until: Optional[int] = None     # Unix ms
    delay_seconds: Optional[int] = None   # +ve = late, -ve = early
    origin_ref: Optional[str] = None      # NaPTAN AtcoCode
    destination_ref: Optional[str] = None # NaPTAN AtcoCode
    block_ref: Optional[str] = None
    occupancy: Optional[str] = None       # Optional SIRI field
    progress_status: Optional[str] = None # SIRI ProgressStatus: onTime, delayed, cancelled, noProgress, offRoute
    aimed_departure_time: Optional[int] = None    # MonitoredCall scheduled depart (Unix ms)
    expected_departure_time: Optional[int] = None # MonitoredCall predicted depart (Unix ms)


# ---------------------------------------------------------------------------
# Rail — TRUST Messages (0001-0008)
# ---------------------------------------------------------------------------
@dataclass
class TrainActivation:
    """TRUST 0001 — Train Activation."""
    msg_type: str  # "0001"
    train_id: str
    train_uid: str
    train_service_code: str
    toc_id: str
    schedule_source: str
    schedule_type: str
    sched_origin_stanox: str
    origin_dep_timestamp: Optional[int] = None
    tp_origin_timestamp: Optional[str] = None
    schedule_wtt_id: Optional[str] = None
    creation_timestamp: Optional[int] = None


@dataclass
class TrainMovement:
    """TRUST 0003 — Train Movement (arrival or departure)."""
    msg_type: str  # "0003"
    train_id: str
    train_service_code: str
    toc_id: str
    event_type: str              # "ARRIVAL" or "DEPARTURE"
    planned_event_type: str      # "ARRIVAL", "DEPARTURE", or "DESTINATION"
    loc_stanox: str
    actual_timestamp: Optional[int] = None
    planned_timestamp: Optional[int] = None
    gbtt_timestamp: Optional[int] = None
    timetable_variation: int = 0
    variation_status: str = ""   # "ON TIME", "EARLY", "LATE", "OFF ROUTE"
    platform: str = ""
    direction_ind: str = ""      # "UP" or "DOWN"
    train_terminated: str = "false"
    delay_monitoring_point: str = "false"
    offroute_ind: str = "false"
    next_report_stanox: str = ""
    next_report_run_time: str = ""
    correction_ind: str = "false"
    event_source: str = ""       # "AUTOMATIC" or "MANUAL"


@dataclass
class TrainCancellation:
    """TRUST 0002 — Train Cancellation."""
    msg_type: str  # "0002"
    train_id: str
    train_service_code: str
    toc_id: str
    loc_stanox: str
    canx_type: str               # "ON CALL", "AT ORIGIN", "EN ROUTE", "OUT OF PLAN"
    canx_reason_code: str
    canx_timestamp: Optional[int] = None
    dep_timestamp: Optional[int] = None


@dataclass
class TrainReinstatement:
    """TRUST 0005 — Train Reinstatement."""
    msg_type: str  # "0005"
    train_id: str
    train_service_code: str
    toc_id: str
    loc_stanox: str
    dep_timestamp: Optional[int] = None
    reinstatement_timestamp: Optional[int] = None


@dataclass
class ChangeOfOrigin:
    """TRUST 0006 — Change of Origin."""
    msg_type: str  # "0006"
    train_id: str
    train_service_code: str
    toc_id: str
    loc_stanox: str
    reason_code: str
    dep_timestamp: Optional[int] = None
    coo_timestamp: Optional[int] = None


@dataclass
class ChangeOfIdentity:
    """TRUST 0007 — Change of Identity. The train re-signs under a new ID."""
    msg_type: str  # "0007"
    train_id: str
    revised_train_id: str
    train_service_code: str
    toc_id: str
    event_timestamp: Optional[int] = None


@dataclass
class ChangeOfLocation:
    """TRUST 0008 — Change of Location. Train jumps stanox without movement."""
    msg_type: str  # "0008"
    train_id: str
    train_service_code: str
    toc_id: str
    loc_stanox: str
    original_loc_stanox: str
    dep_timestamp: Optional[int] = None
    original_loc_timestamp: Optional[int] = None
    event_timestamp: Optional[int] = None


# ---------------------------------------------------------------------------
# Rail — Train Describer (TD) Messages
# ---------------------------------------------------------------------------
@dataclass
class TDBerthStep:
    """TD C-Class CA message — train moved between berths."""
    area_id: str
    from_berth: str
    to_berth: str
    descr: str       # 4-char headcode
    timestamp: int    # Unix ms


@dataclass
class TDBerthCancel:
    """TD C-Class CB message — berth cleared."""
    area_id: str
    from_berth: str
    descr: str
    timestamp: int


@dataclass
class TDBerthInterpose:
    """TD C-Class CC message — berth overwritten."""
    area_id: str
    to_berth: str
    descr: str
    timestamp: int


@dataclass
class TDSignalUpdate:
    """TD S-Class SF message — signalling element update."""
    area_id: str
    address: str
    data: str        # Hex bytes
    timestamp: int


# ---------------------------------------------------------------------------
# Rail — Departure Board Entry
# ---------------------------------------------------------------------------
@dataclass
class DepartureEntry:
    """A single service on a station departure board."""
    service_id: str
    operator: str
    operator_code: str
    destination: str
    scheduled_time: str        # HH:MM
    expected_time: Optional[str] = None
    platform: Optional[str] = None
    status: str = "on-time"    # on-time, delayed, cancelled
    delay_mins: int = 0
    cancellation_reason: Optional[str] = None
    calling_points: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Rail — Reference Data
# ---------------------------------------------------------------------------
@dataclass
class CorpusEntry:
    """A CORPUS location record — maps between code systems."""
    stanox: str
    tiploc: str
    crs: str               # 3-alpha code
    nlc: str
    nlc_desc: str
    nlc_desc16: str
    uic: str = ""


@dataclass
class SmartEntry:
    """A SMART berth-to-location mapping."""
    td: str                 # Train describer area
    from_berth: str
    to_berth: str
    stanox: str
    event: str              # A/B/C/D
    step_type: str          # B/F/C/D/I/T/E
    platform: str = ""
    berth_offset: int = 0   # Seconds offset from berth event to TRUST time
    stanme: str = ""
    from_line: str = ""
    to_line: str = ""
    route: str = ""
    comment: str = ""


# ---------------------------------------------------------------------------
# Weather
# ---------------------------------------------------------------------------
@dataclass
class WeatherData:
    """Current weather for a location."""
    latitude: float
    longitude: float
    temperature: float       # Celsius
    feels_like: float
    humidity: int
    description: str
    icon: str                # Icon code for /weather/icons/{icon}
    wind_speed: float        # m/s
    wind_direction: int      # degrees
    visibility: Optional[int] = None
    pressure: Optional[int] = None
    timestamp: Optional[int] = None


# ---------------------------------------------------------------------------
# Road
# ---------------------------------------------------------------------------
@dataclass
class RoadVMSMessage:
    """A Variable Message Sign display from National Highways."""
    sign_id: str
    description: str
    message_lines: list      # Lines of text on the sign
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timestamp: Optional[int] = None
