"""
Live data processing framework for transport.scc.lancs.ac.uk feeds.

Handles all HTTP REST endpoints, STOMP streaming feeds, and large static
datasets with efficient parsing, region filtering, and tiered caching.
"""

from live_data.manager import TransportFeedManager

__all__ = ["TransportFeedManager"]
