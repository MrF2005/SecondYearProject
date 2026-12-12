"""
TRUST (Train Running and Unscheduled Service Tracking) message type definitions.
Used for parsing and routing messages from the /topic/TRAIN_MVT_ALL_TOC STOMP feed.

Each message arrives as a JSON object with a 'header' and 'body'. The msg_type
in the header identifies which type below applies.

Reference: Appendix B of the project specification.
"""

TRUST_MESSAGE_TYPES = {
    "0001": {
        "name": "Train Activation",
        "description": "Signals that a train is being called / activated in TRUST.",
        "body_fields": [
            "schedule_source", "train_file_address", "schedule_end_date",
            "train_id", "tp_origin_timestamp", "creation_timestamp",
            "tp_origin_stanox", "origin_dep_timestamp", "train_service_code",
            "toc_id", "d1266_record_number", "train_call_type", "train_uid",
            "train_call_mode", "schedule_type", "sched_origin_stanox",
            "schedule_wtt_id", "schedule_start_date",
        ],
    },
    "0002": {
        "name": "Train Cancellation",
        "description": "Signals that a train has been cancelled. Includes a delay reason code.",
        "body_fields": [
            "train_file_address", "train_service_code", "orig_loc_stanox",
            "toc_id", "dep_timestamp", "division_code", "loc_stanox",
            "canx_timestamp", "canx_reason_code", "train_id",
            "orig_loc_timestamp", "canx_type",
        ],
    },
    "0003": {
        "name": "Train Movement",
        "description": "Reports an arrival or departure event at a location.",
        "body_fields": [
            "event_type", "gbtt_timestamp", "original_loc_stanox",
            "planned_timestamp", "timetable_variation", "original_loc_timestamp",
            "current_train_id", "delay_monitoring_point", "next_report_run_time",
            "reporting_stanox", "actual_timestamp", "correction_ind",
            "event_source", "train_file_address", "platform", "division_code",
            "train_terminated", "train_id", "offroute_ind", "variation_status",
            "train_service_code", "toc_id", "loc_stanox", "auto_expected",
            "direction_ind", "route", "planned_event_type",
            "next_report_stanox", "line_ind",
        ],
    },
    "0004": {
        "name": "Unidentified Train",
        "description": "Not used in production. Can be safely ignored.",
        "body_fields": [],
    },
    "0005": {
        "name": "Train Reinstatement",
        "description": "Signals that a previously cancelled train has been reinstated.",
        "body_fields": [
            "current_train_id", "original_loc_timestamp", "train_file_address",
            "train_service_code", "toc_id", "dep_timestamp", "division_code",
            "loc_stanox", "train_id", "original_loc_stanox",
            "reinstatement_timestamp",
        ],
    },
    "0006": {
        "name": "Change of Origin",
        "description": "Signals that a train's origin location has changed.",
        "body_fields": [
            "reason_code", "current_train_id", "original_loc_timestamp",
            "train_file_address", "train_service_code", "toc_id",
            "dep_timestamp", "coo_timestamp", "division_code", "loc_stanox",
            "train_id", "original_loc_stanox",
        ],
    },
    "0007": {
        "name": "Change of Identity",
        "description": (
            "Signals that a train has changed its identity, typically for freight "
            "trains that swap to a different traction class mid-route."
        ),
        "body_fields": [
            "current_train_id", "train_file_address", "train_service_code",
            "revised_train_id", "train_id", "event_timestamp",
        ],
    },
    "0008": {
        "name": "Change of Location",
        "description": "Signals that a train's scheduled calling point has changed.",
        "body_fields": [
            "original_loc_timestamp", "current_train_id", "train_file_address",
            "train_service_code", "dep_timestamp", "loc_stanox", "train_id",
            "original_loc_stanox", "event_timestamp",
        ],
    },
}

# Schedule type indicators used in 0001 activation messages (schedule_type field)
SCHEDULE_TYPES = {
    "P": {"name": "Permanent (LTP)", "abbreviation": "WTT",
          "description": "Working Timetable: base schedule from Long-Term Planning"},
    "O": {"name": "Overlay (LTP)", "abbreviation": "VAR",
          "description": "Variation to schedule created as part of LTP process"},
    "C": {"name": "Cancellation (LTP)", "abbreviation": "CAN",
          "description": "Planned cancellation of an LTP schedule"},
    "N": {"name": "Short-Term Planned (STP)", "abbreviation": "STP",
          "description": "Schedule created as part of Short-Term Planning process"},
}

# TD area codes relevant to the region (used in Train Describer messages)
TD_AREAS = {
    "PX": "Preston Signal Box area",
    "M9": "Manchester ROC – covers Blackpool area",
}


def get_message_type(msg_type: str) -> dict:
    """Return metadata for a given TRUST message type string (e.g. '0003')."""
    return TRUST_MESSAGE_TYPES.get(msg_type)


def get_message_name(msg_type: str) -> str:
    """Return the human-readable name for a TRUST message type."""
    entry = TRUST_MESSAGE_TYPES.get(msg_type)
    return entry["name"] if entry else "Unknown"


def get_schedule_type(indicator: str) -> dict:
    """Return schedule type info for a schedule_type indicator character."""
    return SCHEDULE_TYPES.get(indicator.upper())


def is_production_message(msg_type: str) -> bool:
    """Return False for message types not used in production (i.e. 0004)."""
    return msg_type != "0004"
