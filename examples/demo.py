"""Build line protocol from synthetic sensor readings, then batch it.

Two made-up sensors report twice, a second apart. The demo turns each reading into
one line, prints the lines, and groups them into payloads under a byte limit the
way a writer would before sending them.

The readings are invented and the timestamps are fixed, so the output is the same
on every run. Nothing is sent anywhere: this module produces text, and whatever
talks to InfluxDB sends it.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lineproto import Unsigned, batch, line  # noqa: E402

BASE_NS = 1_735_632_000_000_000_000
PAYLOAD_BYTES = 300

READINGS = [
    ("roof top", "a1", 0, {"temperature": 25.5, "humidity": 61, "battery_v": 3.98}),
    ("roof top", "a1", 1, {"temperature": 25.7, "humidity": 61, "battery_v": 3.97}),
    ("basement", "b2", 0, {"temperature": 18.25, "humidity": 72, "battery_v": 4.05}),
    ("basement", "b2", 1, {"temperature": 18.20, "humidity": 73, "battery_v": 4.05}),
]


def main() -> None:
    lines = []
    for site, device, second, fields in READINGS:
        tags = {"site": site, "device": device, "unit": "c"}
        payload = dict(fields)
        payload["uptime_s"] = Unsigned(second * 60)
        lines.append(line("environment", tags, payload, BASE_NS + second * 1_000_000_000))

    print("synthetic readings from two sensors, one second apart")
    print()
    print("lines:")
    for text in lines:
        print("  %s" % text)

    payloads = batch(lines, max_bytes=PAYLOAD_BYTES)
    print()
    print("batched into payloads of at most %d bytes: %d payloads"
          % (PAYLOAD_BYTES, len(payloads)))
    for index, payload in enumerate(payloads, start=1):
        count = len(payload.split("\n"))
        print("  payload %d: %d line%s, %d bytes"
              % (index, count, "" if count == 1 else "s", len(payload.encode("utf-8"))))
    print()
    print("payload 1 as a writer would put it on the wire:")
    for text in payloads[0].split("\n"):
        print("  %s" % text)
    print()
    print("the site name has a space in it, so it is escaped in the tag value and the")
    print("integer fields carry the i suffix; without both the server rejects the line")


if __name__ == "__main__":
    main()
