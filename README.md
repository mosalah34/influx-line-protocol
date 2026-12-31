# influx-line-protocol

Build InfluxDB line protocol from sensor readings, with the escaping done right.

Line protocol is a single line of text per point:

```
environment,device=a1,site=roof\ top,unit=c temperature=25.5,humidity=61i 1735632000000000000
```

One measurement, any number of tags, at least one field, and an optional
timestamp in nanoseconds. It looks simple until a value contains a space, a comma
or an equals sign, or an integer is written without its `i` suffix and the server
quietly stores it as a float. This package applies those rules for you and
produces the text.

No dependencies, no HTTP client, no InfluxDB library: it builds the lines and
leaves sending them to whatever already talks to the database.

## The escaping rules it applies

| Part | Escapes |
| --- | --- |
| measurement | comma, space |
| tag key, tag value, field key | comma, equals sign, space |
| string field value | double quote, backslash, then wrapped in double quotes |

Field types are written the way the server expects them: `3i` for an integer, `7u`
for an unsigned one, `25.5` for a float, `true` and `false` for booleans, and
`"quoted"` for strings.

## Use

```python
from lineproto import Unsigned, batch, line

text = line(
    "environment",
    {"site": "roof top", "device": "a1"},
    {"temperature": 25.5, "humidity": 61, "uptime_s": Unsigned(60)},
    timestamp_ns=1735632000000000000,
)
# environment,device=a1,site=roof\ top temperature=25.5,humidity=61i,uptime_s=60u 1735632000000000000

for payload in batch(lines, max_bytes=5000):
    client.write(payload)
```

Tags are written in sorted order, which is what the server's own guidance
recommends for query performance.

## API

| Call | Meaning |
| --- | --- |
| `line(measurement, tags=None, fields=None, timestamp_ns=None)` | One line. At least one field is required. |
| `batch(lines, max_bytes=5000)` | Payloads of newline joined lines, each at most `max_bytes` of UTF-8. |
| `escape_measurement(name)`, `escape_key(key)`, `escape_tag_value(value)` | The escaping on its own. |
| `escape_string_value(value)` | Quote and escape a string field value. |
| `format_field_value(value)` | The field text for one Python value. |
| `Unsigned(n)` | An integer that should carry the `u` suffix. |
| `LineProtocolError` | A missing name, an empty tag value, a line with no fields, a value line protocol cannot carry, or a bad timestamp. |

Values the server cannot store are refused rather than written: NaN and infinity,
`None`, lists, an integer outside the signed 64-bit range, a negative timestamp,
and a line longer than the batch limit. A line with no fields is refused too,
because the server rejects it.

## Demo

`examples/demo.py` builds four lines from two made-up sensors reporting a second
apart, then batches them under a 300 byte limit. The readings and the timestamps
are invented and fixed, so the output is the same on every run, and nothing is
sent anywhere.

```
python examples/demo.py
```

Output:

```
synthetic readings from two sensors, one second apart

lines:
  environment,device=a1,site=roof\ top,unit=c temperature=25.5,humidity=61i,battery_v=3.98,uptime_s=0u 1735632000000000000
  environment,device=a1,site=roof\ top,unit=c temperature=25.7,humidity=61i,battery_v=3.97,uptime_s=60u 1735632001000000000
  environment,device=b2,site=basement,unit=c temperature=18.25,humidity=72i,battery_v=4.05,uptime_s=0u 1735632000000000000
  environment,device=b2,site=basement,unit=c temperature=18.2,humidity=73i,battery_v=4.05,uptime_s=60u 1735632001000000000

batched into payloads of at most 300 bytes: 2 payloads
  payload 1: 2 lines, 242 bytes
  payload 2: 2 lines, 241 bytes

payload 1 as a writer would put it on the wire:
  environment,device=a1,site=roof\ top,unit=c temperature=25.5,humidity=61i,battery_v=3.98,uptime_s=0u 1735632000000000000
  environment,device=a1,site=roof\ top,unit=c temperature=25.7,humidity=61i,battery_v=3.97,uptime_s=60u 1735632001000000000

the site name has a space in it, so it is escaped in the tag value and the
integer fields carry the i suffix; without both the server rejects the line
```

## Tests

```
python -m pytest
```

31 tests: each escaping rule on its own and in a full line, sorted tags, the `i`
and `u` suffixes, booleans not being written as integers, floats keeping their
decimal point, the timestamp range, every refusal listed above, and batching by
UTF-8 byte count including a multi-byte character.

## Notes and limits

- Text only. There is no HTTP write, no batching by count or timeout, no retry and
  no line ordering beyond what you pass in.
- `batch` measures the UTF-8 byte length of each line, which is what a request
  body costs. It does not know your client's own limits; pass the smaller of the
  two.
- Floats are written with Python's shortest round-trip form, so `25.0` stays
  `25.0` and `0.1` stays `0.1`. If you need a fixed number of decimals, format the
  value yourself before handing it over.
- Nothing here has been run against a live InfluxDB server; the output follows the
  documented line protocol grammar and is exercised on a desktop only.
