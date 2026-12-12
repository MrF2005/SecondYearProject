# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Shared pytest fixtures and path wiring.

The backend package layout uses implicit top-level imports (``from live_data
...``, ``from routes ...``) instead of a ``backend.*`` namespace, so we
insert the backend directory onto ``sys.path`` before any test module runs.
Matches how ``python app.py`` resolves imports in production.
"""
from __future__ import annotations

import os
import sys

_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)
