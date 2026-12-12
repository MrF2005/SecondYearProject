"""
Polls road VMS (Variable Message Sign) data from /road/vms.
"""

from __future__ import annotations
import logging
import time
from dataclasses import asdict

from live_data.feeds.base import BasePoller
from live_data.client import fetch
from live_data.config import ROAD_VMS_PATH, ROAD_VMS_POLL_INTERVAL
from live_data.parsers.road import parse_vms
from live_data.store import DataStore

log = logging.getLogger(__name__)


class RoadVMSPoller(BasePoller):
    """Polls road VMS data periodically."""

    def __init__(self, store: DataStore):
        super().__init__("road-vms", ROAD_VMS_POLL_INTERVAL)
        self.store = store

    def poll_once(self) -> None:
        resp = fetch(ROAD_VMS_PATH)
        messages = parse_vms(resp.content)

        vms_list = [asdict(m) for m in messages]
        self.store.set_road_vms(vms_list)

        log.debug("Road VMS poll: %d signs", len(vms_list))
