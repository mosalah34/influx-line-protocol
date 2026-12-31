"""InfluxDB line protocol: build a line from a reading, and batch lines.

A line looks like this:

    measurement,tag=value,tag=value field=1.5,field2=3i 1700000000000000000

There is one measurement, any number of tags, at least one field, and an optional
timestamp in nanoseconds. The parts are separated by spaces, tags and fields by
commas, and a tag or field key from its value by an equals sign.

The escaping rules are the part that bites:

* a measurement escapes commas and spaces
* a tag key, a tag value and a field key escape commas, equals signs and spaces
* a string field value escapes double quotes and backslashes, and is wrapped in
  double quotes
* an integer field value carries an ``i`` suffix, an unsigned one a ``u`` suffix

Getting one of those wrong writes a line the server rejects, or worse, a line it
accepts with the wrong measurement name. This module applies them for you.

No dependencies, no HTTP, no client: it produces the text and leaves sending it
to whatever already talks to InfluxDB.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

MAX_TIMESTAMP_NS = 9223372036854775807


class LineProtocolError(ValueError):
    """Raised for a name, a value or a timestamp line protocol cannot carry."""


class Unsigned(int):
    """An integer that should be written with the unsigned ``u`` suffix."""

    def __new__(cls, value: int) -> "Unsigned":
        if value < 0:
            raise LineProtocolError("an unsigned field cannot be negative: %r" % (value,))
        return int.__new__(cls, value)


def escape_measurement(name: str) -> str:
    """Escape a measurement name: commas and spaces."""
    text = _name(name, "measurement")
    return text.replace(",", "\\,").replace(" ", "\\ ")


def escape_key(key: str) -> str:
    """Escape a tag key or a field key: commas, equals signs and spaces."""
    text = _name(key, "key")
    return text.replace(",", "\\,").replace("=", "\\=").replace(" ", "\\ ")


def escape_tag_value(value: str) -> str:
    """Escape a tag value: commas, equals signs and spaces."""
    return escape_key(value)


def escape_string_value(value: str) -> str:
    """Escape a string field value and wrap it in double quotes."""
    text = str(value)
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return '"%s"' % escaped


def format_field_value(value: Any) -> str:
    """The field part of a line for one value."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Unsigned):
        return "%du" % int(value)
    if isinstance(value, int):
        if not -(2 ** 63) <= value <= MAX_TIMESTAMP_NS:
            raise LineProtocolError("integer field out of range: %r" % (value,))
        return "%di" % value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise LineProtocolError("InfluxDB cannot store %r" % (value,))
        return repr(float(value))
    if isinstance(value, str):
        return escape_string_value(value)
    raise LineProtocolError("cannot write a %s as a field value" % (type(value).__name__,))


def line(
    measurement: str,
    tags: Optional[Mapping[str, str]] = None,
    fields: Optional[Mapping[str, Any]] = None,
    timestamp_ns: Optional[int] = None,
) -> str:
    """One line of line protocol.

    Tags are written in sorted order, which is what the server's own guidance
    recommends for query performance. At least one field is required: a line with
    no fields is not valid.
    """
    head = escape_measurement(measurement)
    for key in sorted(tags or {}):
        value = tags[key]
        if value is None or str(value) == "":
            raise LineProtocolError("tag %r has an empty value" % (key,))
        head += ",%s=%s" % (escape_key(str(key)), escape_tag_value(str(value)))

    if not fields:
        raise LineProtocolError("a line needs at least one field")
    parts = []
    for key in fields:
        parts.append("%s=%s" % (escape_key(str(key)), format_field_value(fields[key])))
    body = "%s %s" % (head, ",".join(parts))

    if timestamp_ns is None:
        return body
    if isinstance(timestamp_ns, bool) or not isinstance(timestamp_ns, int):
        raise LineProtocolError("timestamp must be an integer of nanoseconds")
    if not 0 <= timestamp_ns <= MAX_TIMESTAMP_NS:
        raise LineProtocolError("timestamp out of range: %r" % (timestamp_ns,))
    return "%s %d" % (body, timestamp_ns)


def batch(lines: Iterable[str], max_bytes: int = 5000) -> List[str]:
    """Group lines into payloads of at most ``max_bytes`` bytes each.

    Lines are joined by newlines, which is what the write endpoint expects. A
    single line larger than the limit is an error rather than a payload the server
    will reject.
    """
    if max_bytes < 1:
        raise LineProtocolError("max_bytes must be at least 1")
    payloads: List[str] = []
    current: List[str] = []
    size = 0
    for item in lines:
        text = item.strip()
        if not text:
            raise LineProtocolError("a line must not be empty")
        if "\n" in text:
            raise LineProtocolError("a line must not contain a newline")
        length = len(text.encode("utf-8"))
        if length > max_bytes:
            raise LineProtocolError(
                "a line of %d bytes does not fit in a payload of %d" % (length, max_bytes)
            )
        extra = length + (1 if current else 0)
        if size + extra > max_bytes:
            payloads.append("\n".join(current))
            current = [text]
            size = length
        else:
            current.append(text)
            size += extra
    if current:
        payloads.append("\n".join(current))
    return payloads


def _name(value: str, what: str) -> str:
    if not isinstance(value, str) or value == "":
        raise LineProtocolError("a %s needs a name" % (what,))
    if "\n" in value or "\r" in value:
        raise LineProtocolError("a %s cannot contain a line break" % (what,))
    return value
