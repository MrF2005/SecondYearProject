"""
Downloads regional TransXChange datasets from transport.scc.lancs.ac.uk and
yields the inner XML members as (filename, bytes).

The `/bus/times/{NOC}` JSON endpoint lists datasets with download URLs for zips
that contain 100+ per-line TXC XML files each. We filter datasets by
administrative area so we only pull data relevant to the Preston/Lancaster
region.
"""
from __future__ import annotations

import io
import logging
import zipfile
from typing import Iterable, Iterator, Sequence, Tuple

from live_data.client import fetch_json, get_session
from live_data.config import (
    BUS_OPERATORS,
    BUS_TIMES_PATH,
    HTTP_TIMEOUT_LARGE,
)

log = logging.getLogger(__name__)

# Administrative areas that cover our region bbox (Preston → Lancaster → Morecambe).
_RELEVANT_AREAS = {
    "Blackburn with Darwen",
    "Blackpool",
    "Cumbria",
    "Lancashire",
    "Greater Manchester",
    "Merseyside",
}


def _dataset_is_relevant(ds: dict) -> bool:
    areas = {a.get("name", "") for a in ds.get("adminAreas", []) or []}
    return bool(areas & _RELEVANT_AREAS)


def list_datasets(noc: str) -> list[dict]:
    """Call /bus/times/{noc} and return the list of dataset records."""
    try:
        payload = fetch_json(f"{BUS_TIMES_PATH}/{noc}")
    except Exception as exc:
        log.warning("bus/times/%s failed: %s", noc, exc)
        return []

    if isinstance(payload, dict):
        return payload.get("results", []) or []
    return payload or []


def relevant_datasets(nocs: Sequence[str] | None = None) -> list[dict]:
    """
    For each operator NOC, return datasets whose adminAreas cover our region.

    Deduplicates by dataset id so the same dataset referenced by multiple NOCs
    (common for Stagecoach) is fetched once.
    """
    nocs = nocs or list(BUS_OPERATORS)
    seen: set[int] = set()
    out: list[dict] = []
    for noc in nocs:
        for ds in list_datasets(noc):
            did = ds.get("id")
            if did is None or did in seen:
                continue
            if _dataset_is_relevant(ds):
                seen.add(did)
                out.append(ds)
    return out


def stream_dataset_xmls(dataset_url: str) -> Iterator[Tuple[str, bytes]]:
    """
    Download a dataset zip and yield (member_name, xml_bytes) for each .xml inside.

    The upstream server redirects http → https, so we go through the shared
    Session which follows redirects and handles TLS.
    """
    log.info("Downloading dataset %s", dataset_url)
    resp = get_session().get(dataset_url, timeout=HTTP_TIMEOUT_LARGE,
                             stream=False)
    resp.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        members = [m for m in zf.namelist() if m.lower().endswith(".xml")]
        log.info("  %d XML members", len(members))
        for name in members:
            try:
                yield name, zf.read(name)
            except Exception as exc:
                log.warning("Failed to read %s from zip: %s", name, exc)


def stream_all_regional_xmls(nocs: Sequence[str] | None = None,
                             ) -> Iterable[Tuple[str, bytes]]:
    """Iterate every XML across every relevant dataset for our operators."""
    datasets = relevant_datasets(nocs)
    log.info("Regional datasets: %d", len(datasets))
    for ds in datasets:
        url = ds.get("url")
        if not url:
            continue
        try:
            yield from stream_dataset_xmls(url)
        except Exception as exc:
            log.warning("Dataset %s failed: %s", ds.get("id"), exc)
