"""InfluxDB line protocol.

``line()`` builds one line from a measurement, tags, fields and an optional
timestamp in nanoseconds, with the escaping applied for you. ``batch()`` groups
lines into payloads under a byte limit, and ``Unsigned`` marks an integer that
should carry the ``u`` suffix.

Pure Python, no dependencies, no HTTP client.
"""

from .lines import (
    MAX_TIMESTAMP_NS,
    LineProtocolError,
    Unsigned,
    batch,
    escape_key,
    escape_measurement,
    escape_string_value,
    escape_tag_value,
    format_field_value,
    line,
)

__all__ = [
    "MAX_TIMESTAMP_NS",
    "LineProtocolError",
    "Unsigned",
    "batch",
    "escape_key",
    "escape_measurement",
    "escape_string_value",
    "escape_tag_value",
    "format_field_value",
    "line",
]

__version__ = "0.1.0"
