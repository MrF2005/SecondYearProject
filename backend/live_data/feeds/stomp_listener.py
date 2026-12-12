"""
STOMP feed listener for live rail data streams.

Connects to transport.scc.lancs.ac.uk:61613 and subscribes to:
  - /topic/TRAIN_MVT_ALL_TOC  (TRUST: ~30-hundreds msgs/min)
  - /topic/TD_ALL_SIG_AREA    (Train Describer: ~230-thousands msgs/min)
  - /topic/VSTP_ALL           (VSTP timetable updates)
  - /topic/TSR_ALL_ROUTE      (Temp Speed Restrictions: weekly)

Each subscription gets a distinct ID. Messages are parsed and dispatched
to the data store with region filtering applied at parse time.
"""

from __future__ import annotations
import json
import logging
import threading
import time
from typing import Optional

import stomp

from live_data.config import (
    STOMP_HOST,
    STOMP_PORT,
    STOMP_VHOST,
    STOMP_USER,
    STOMP_PASS,
    TOPIC_TRUST,
    TOPIC_TD,
    TOPIC_VSTP,
    TOPIC_TSR,
)
from live_data.parsers.trust import parse_trust_batch
from live_data.parsers.td import parse_td_batch
from live_data.store import DataStore

log = logging.getLogger(__name__)


class _StompListener(stomp.ConnectionListener):
    """
    Handles incoming STOMP messages and dispatches them to parsers/store.

    All callbacks run in the stomp.py receiver thread, so processing
    must be fast. Parsing and region filtering are O(n) in batch size,
    which is acceptable for the expected throughput.
    """

    def __init__(self, store: DataStore, history=None, stanox_to_crs=None):
        self.store = store
        # History writes are opportunistic — the history store may be None in
        # tests, and stanox_to_crs is a callable provided by the feed manager
        # so we can resolve a CRS code without a circular import.
        self._history = history
        self._stanox_to_crs = stanox_to_crs or (lambda _s: "")
        self._msg_count = 0
        self._error_count = 0

    def on_message(self, frame) -> None:
        """Called for each incoming STOMP message frame."""
        destination = frame.headers.get("destination", "")
        body = frame.body

        try:
            if destination == TOPIC_TRUST:
                self._handle_trust(body)
            elif destination == TOPIC_TD:
                self._handle_td(body)
            elif destination == TOPIC_VSTP:
                self._handle_vstp(body)
            elif destination == TOPIC_TSR:
                self._handle_tsr(body)
            else:
                log.debug("Unknown STOMP destination: %s", destination)

            self._msg_count += 1

        except Exception as e:
            self._error_count += 1
            log.warning("STOMP message handling error on %s: %s",
                        destination, e)

    def on_error(self, frame) -> None:
        log.error("STOMP error frame: %s", frame.body)
        self._error_count += 1

    def on_disconnected(self) -> None:
        log.warning("STOMP disconnected")

    def on_connected(self, frame) -> None:
        log.info("STOMP connected (server: %s)",
                 frame.headers.get("server", "unknown"))

    def on_heartbeat_timeout(self) -> None:
        log.warning("STOMP heartbeat timeout")

    # -------------------------------------------------------------------
    # Dispatchers
    # -------------------------------------------------------------------
    def _handle_trust(self, body: str) -> None:
        """Parse and store TRUST train movement messages."""
        results = parse_trust_batch(body)
        for msg_type, parsed in results:
            if msg_type == "0001":
                # Activation: create train entry
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "train_uid": parsed.train_uid,
                    "toc_id": parsed.toc_id,
                    "train_service_code": parsed.train_service_code,
                    "schedule_source": parsed.schedule_source,
                    "sched_origin_stanox": parsed.sched_origin_stanox,
                    "origin_dep_timestamp": parsed.origin_dep_timestamp,
                    "status": "activated",
                })
            elif msg_type == "0002":
                # Cancellation
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "status": "cancelled",
                    "canx_type": parsed.canx_type,
                    "canx_reason_code": parsed.canx_reason_code,
                    "loc_stanox": parsed.loc_stanox,
                })
            elif msg_type == "0003":
                # Movement
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "toc_id": parsed.toc_id,
                    "event_type": parsed.event_type,
                    "loc_stanox": parsed.loc_stanox,
                    "actual_timestamp": parsed.actual_timestamp,
                    "planned_timestamp": parsed.planned_timestamp,
                    "timetable_variation": parsed.timetable_variation,
                    "variation_status": parsed.variation_status,
                    "platform": parsed.platform,
                    "direction_ind": parsed.direction_ind,
                    "train_terminated": parsed.train_terminated,
                    "status": "terminated" if parsed.train_terminated == "true" else "running",
                })
                # Append to the rolling history DB so the reliability
                # endpoint has data to aggregate. Best-effort only; DB
                # errors must not kill the STOMP pump.
                if self._history is not None:
                    try:
                        crs = self._stanox_to_crs(parsed.loc_stanox) or ""
                        self._history.record_movement(
                            train_id=parsed.train_id,
                            toc_id=parsed.toc_id,
                            crs=crs,
                            stanox=parsed.loc_stanox,
                            event_type=parsed.event_type,
                            variation_mins=parsed.timetable_variation,
                            variation_status=parsed.variation_status,
                            actual_ts=parsed.actual_timestamp,
                        )
                    except Exception as hist_exc:
                        log.debug("history insert failed: %s", hist_exc)
            elif msg_type == "0005":
                # Reinstatement
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "status": "reinstated",
                    "loc_stanox": parsed.loc_stanox,
                })
            elif msg_type == "0006":
                # Change of origin
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "status": "origin_changed",
                    "loc_stanox": parsed.loc_stanox,
                    "reason_code": parsed.reason_code,
                })
            elif msg_type == "0007":
                # Change of identity — re-key the train's state under its new id.
                self.store.rename_train(
                    parsed.train_id, parsed.revised_train_id, {
                        "train_id": parsed.revised_train_id,
                        "revised_train_id": parsed.revised_train_id,
                        "previous_train_id": parsed.train_id,
                        "toc_id": parsed.toc_id,
                        "status": "identity_changed",
                    },
                )
            elif msg_type == "0008":
                # Change of location — record both the new and previous stanox.
                self.store.update_train(parsed.train_id, {
                    "train_id": parsed.train_id,
                    "toc_id": parsed.toc_id,
                    "loc_stanox": parsed.loc_stanox,
                    "original_loc_stanox": parsed.original_loc_stanox,
                    "status": "location_changed",
                })

    def _handle_td(self, body: str) -> None:
        """Parse and store Train Describer messages."""
        results = parse_td_batch(body, filter_areas=True)
        for msg_type, parsed in results:
            if msg_type == "CA":
                self.store.td_step(
                    parsed.area_id, parsed.from_berth,
                    parsed.to_berth, parsed.descr,
                )
            elif msg_type == "CB":
                self.store.td_cancel(parsed.area_id, parsed.from_berth)
            elif msg_type == "CC":
                self.store.td_interpose(
                    parsed.area_id, parsed.to_berth, parsed.descr,
                )
            elif msg_type in ("SF", "SG", "SH"):
                # S-class signalling-element updates — store the hex state
                # so the signalling view can render real data.
                self.store.sig_update(
                    parsed.area_id, parsed.address, parsed.data, msg_type,
                )

    def _handle_vstp(self, body: str) -> None:
        """Parse and store VSTP timetable updates."""
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return

        # VSTP messages contain schedule updates
        if isinstance(data, dict):
            vstp = data.get("VSTPCIFMsgV1", data)
            schedule = vstp.get("schedule", vstp)
            train_uid = schedule.get("CIF_train_uid", "")
            if train_uid:
                self.store.set_vstp(train_uid, schedule)

    def _handle_tsr(self, body: str) -> None:
        """Parse and store Temporary Speed Restrictions."""
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            return

        if isinstance(data, list):
            self.store.set_tsr(data)
        elif isinstance(data, dict):
            restrictions = data.get("TSRs", data.get("restrictions", [data]))
            self.store.set_tsr(restrictions if isinstance(restrictions, list) else [restrictions])

    @property
    def stats(self) -> dict:
        return {
            "messages_processed": self._msg_count,
            "errors": self._error_count,
        }


class StompFeedListener:
    """
    Manages the STOMP connection lifecycle and subscriptions.

    Handles reconnection with exponential backoff on disconnection.
    """

    def __init__(self, store: DataStore, history=None, stanox_to_crs=None):
        self.store = store
        self._listener = _StompListener(
            store, history=history, stanox_to_crs=stanox_to_crs,
        )
        self._conn: Optional[stomp.Connection] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._connection_loop,
            name="stomp-manager",
            daemon=True,
        )
        self._running = True
        self._thread.start()
        log.info("STOMP feed listener started")

    def stop(self) -> None:
        self._stop_event.set()
        self._running = False
        if self._conn:
            try:
                self._conn.disconnect()
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)
        log.info("STOMP feed listener stopped")

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_connected(self) -> bool:
        return self._conn is not None and self._conn.is_connected()

    @property
    def stats(self) -> dict:
        return {
            "connected": self.is_connected,
            **self._listener.stats,
        }

    def _connection_loop(self) -> None:
        """
        Main loop: connect, subscribe, and reconnect on failure.
        Uses exponential backoff: 1s, 2s, 4s, ... up to 60s.
        """
        backoff = 1

        while not self._stop_event.is_set():
            try:
                self._connect_and_subscribe()
                backoff = 1  # Reset on successful connection

                # Stay connected, checking periodically
                while not self._stop_event.is_set() and self.is_connected:
                    self._stop_event.wait(timeout=5)

                if self._stop_event.is_set():
                    break

                log.warning("STOMP connection lost, reconnecting...")

            except Exception as e:
                log.warning("STOMP connection error: %s — retrying in %ds",
                            e, backoff)

            self._stop_event.wait(timeout=backoff)
            backoff = min(backoff * 2, 60)

        self._running = False

    def _connect_and_subscribe(self) -> None:
        """Establish STOMP connection and subscribe to all topics."""
        self._conn = stomp.Connection(
            [(STOMP_HOST, STOMP_PORT)],
            heartbeats=(10000, 10000),
            reconnect_attempts_max=-1,
        )
        self._conn.set_listener("transport", self._listener)

        log.info("Connecting to STOMP %s:%d ...", STOMP_HOST, STOMP_PORT)
        self._conn.connect(
            username=STOMP_USER,
            passcode=STOMP_PASS,
            wait=True,
            headers={"host": STOMP_VHOST},
        )

        # Subscribe to each topic with a distinct ID
        subscriptions = [
            (TOPIC_TRUST, "1"),
            (TOPIC_TD, "2"),
            (TOPIC_VSTP, "3"),
            (TOPIC_TSR, "4"),
        ]

        for destination, sub_id in subscriptions:
            self._conn.subscribe(
                destination=destination,
                id=sub_id,
                ack="auto",
            )
            log.info("Subscribed to %s (id=%s)", destination, sub_id)
