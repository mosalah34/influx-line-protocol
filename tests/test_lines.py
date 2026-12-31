import pytest

from lineproto import (
    MAX_TIMESTAMP_NS,
    LineProtocolError,
    Unsigned,
    batch,
    escape_key,
    escape_measurement,
    escape_string_value,
    format_field_value,
    line,
)


def test_a_simple_line():
    assert line("temperature", {}, {"value": 21.5}) == "temperature value=21.5"


def test_a_measurement_escapes_commas_and_spaces():
    assert escape_measurement("weather,outside") == "weather\\,outside"
    assert escape_measurement("roof top") == "roof\\ top"


def test_a_key_escapes_commas_equals_and_spaces():
    assert escape_key("a,b=c d") == "a\\,b\\=c\\ d"


def test_a_string_value_is_quoted_and_escaped():
    assert escape_string_value('say "hi"') == '"say \\"hi\\""'
    assert escape_string_value("back\\slash") == '"back\\\\slash"'


def test_tags_are_written_in_sorted_order():
    text = line("m", {"z": "1", "a": "2", "m": "3"}, {"v": 1})
    assert text == "m,a=2,m=3,z=1 v=1i"


def test_a_tag_value_escapes_spaces_and_equals():
    assert line("m", {"site": "roof top", "k": "a=b"}, {"v": 1}) == "m,k=a\\=b,site=roof\\ top v=1i"


def test_an_empty_tag_value_is_refused():
    with pytest.raises(LineProtocolError):
        line("m", {"site": ""}, {"v": 1})


def test_a_measurement_needs_a_name():
    with pytest.raises(LineProtocolError):
        line("", {}, {"v": 1})


def test_a_measurement_cannot_hold_a_line_break():
    with pytest.raises(LineProtocolError):
        line("bad\nname", {}, {"v": 1})


def test_at_least_one_field_is_required():
    with pytest.raises(LineProtocolError):
        line("m", {"a": "1"}, {})


def test_an_integer_field_carries_the_i_suffix():
    assert format_field_value(3) == "3i"
    assert format_field_value(-3) == "-3i"


def test_an_unsigned_field_carries_the_u_suffix():
    assert format_field_value(Unsigned(7)) == "7u"


def test_an_unsigned_field_cannot_be_negative():
    with pytest.raises(LineProtocolError):
        Unsigned(-1)


def test_a_boolean_field_is_a_word():
    assert format_field_value(True) == "true"
    assert format_field_value(False) == "false"


def test_a_boolean_is_not_written_as_an_integer():
    assert line("m", {}, {"on": True}) == "m on=true"


def test_a_float_keeps_its_decimal_point():
    assert format_field_value(25.0) == "25.0"
    assert format_field_value(0.1) == "0.1"


def test_nan_and_infinity_are_refused():
    with pytest.raises(LineProtocolError):
        format_field_value(float("nan"))
    with pytest.raises(LineProtocolError):
        format_field_value(float("inf"))


def test_a_type_line_protocol_cannot_carry_is_refused():
    with pytest.raises(LineProtocolError):
        format_field_value([1, 2])
    with pytest.raises(LineProtocolError):
        format_field_value(None)


def test_a_timestamp_is_appended_in_nanoseconds():
    assert line("m", {}, {"v": 1}, 1700000000000000000) == "m v=1i 1700000000000000000"


def test_a_negative_timestamp_is_refused():
    with pytest.raises(LineProtocolError):
        line("m", {}, {"v": 1}, -1)


def test_a_timestamp_that_is_not_an_integer_is_refused():
    with pytest.raises(LineProtocolError):
        line("m", {}, {"v": 1}, 1.5)


def test_the_largest_timestamp_is_allowed():
    assert line("m", {}, {"v": 1}, MAX_TIMESTAMP_NS).endswith(" 9223372036854775807")


def test_a_line_with_several_fields_keeps_the_order_given():
    text = line("m", {}, {"b": 2, "a": 1, "c": 3})
    assert text == "m b=2i,a=1i,c=3i"


def test_a_full_line_with_every_part():
    text = line(
        "weather,station",
        {"site": "roof top", "unit": "c"},
        {"temperature": 25.5, "count": 3, "ok": True, "label": 'a"b'},
        1700000000000000000,
    )
    assert text == (
        'weather\\,station,site=roof\\ top,unit=c '
        'temperature=25.5,count=3i,ok=true,label="a\\"b" 1700000000000000000'
    )


def test_batching_groups_lines_under_the_limit():
    lines = ["m v=%di" % index for index in range(6)]
    payloads = batch(lines, max_bytes=40)
    assert payloads == [
        "m v=0i\nm v=1i\nm v=2i\nm v=3i\nm v=4i",
        "m v=5i",
    ]


def test_batching_measures_bytes_not_characters():
    lines = ["m label=\"é\""] * 4
    payloads = batch(lines, max_bytes=len(lines[0].encode("utf-8")) * 2 + 1)
    assert len(payloads) == 2


def test_a_line_larger_than_the_limit_is_refused():
    with pytest.raises(LineProtocolError):
        batch(["m value=1234567890i"], max_bytes=10)


def test_an_empty_line_is_refused_in_a_batch():
    with pytest.raises(LineProtocolError):
        batch(["m v=1i", "  "], max_bytes=100)


def test_a_line_with_a_newline_is_refused_in_a_batch():
    with pytest.raises(LineProtocolError):
        batch(["m v=1i\nm v=2i"], max_bytes=100)


def test_a_batch_limit_below_one_is_refused():
    with pytest.raises(LineProtocolError):
        batch(["m v=1i"], max_bytes=0)


def test_batching_nothing_gives_no_payloads():
    assert batch([], max_bytes=100) == []
