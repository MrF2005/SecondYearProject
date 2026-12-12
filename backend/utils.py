import json
import math
import os
import functools
import tempfile
from typing import Any


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres. Not for hot inner loops — callers in
    tight per-element Haversine loops (e.g. bus_service) should inline with
    hoisted trig for speed."""
    r = 6_371_000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


@functools.lru_cache(maxsize=None)
def load_json(filename: str) -> dict:
    path = os.path.join(os.path.dirname(__file__), filename)
    with open(path, 'r') as f:
        return json.load(f)


def load_json_uncached(filename: str) -> Any:
    path = os.path.join(os.path.dirname(__file__), filename)
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(filename: str, data: Any) -> None:
    directory = os.path.dirname(__file__)
    target_path = os.path.join(directory, filename)

    with tempfile.NamedTemporaryFile('w', delete=False, dir=directory, encoding='utf-8') as tmp_file:
        json.dump(data, tmp_file, indent=2)
        tmp_file.write('\n')
        temp_path = tmp_file.name

    os.replace(temp_path, target_path)
    load_json.cache_clear()
