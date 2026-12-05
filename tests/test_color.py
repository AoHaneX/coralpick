import pytest

from coralpick.color import ColorModel, normalize_hex, parse_hex, to_hex, to_rgb_text


@pytest.mark.parametrize(
    "rgb, hex_text",
    [
        ((0, 0, 0), "#000000"),
        ((255, 255, 255), "#FFFFFF"),
        ((128, 128, 128), "#808080"),
        ((255, 0, 0), "#FF0000"),
        ((0, 255, 0), "#00FF00"),
        ((0, 0, 255), "#0000FF"),
        ((1, 254, 16), "#01FE10"),
    ],
)
def test_hex_round_trip(rgb, hex_text):
    assert to_hex(rgb) == hex_text
    assert parse_hex(hex_text) == rgb
    assert parse_hex(hex_text.lower().lstrip("#")) == rgb


@pytest.mark.parametrize("text", ["", "#", "#12345", "1234567", "#GG0000", "12 34 56", "#12345G", "##123456"])
def test_invalid_hex_is_rejected(text):
    assert parse_hex(text) is None


def test_hex_is_normalized_with_hash_and_uppercase():
    assert normalize_hex(" a1b2c3 ") == "#A1B2C3"
    assert to_rgb_text((0, 128, 255)) == "rgb(0, 128, 255)"


def test_channels_must_stay_between_0_and_255():
    model = ColorModel((0, 0, 0))
    for bad in [(-1, 0, 0), (0, 256, 0), (0, 0, 1.5), (True, 0, 0)]:
        with pytest.raises(ValueError):
            model.set_rgb(bad)
    assert model.set_rgb((255, 0, 255)) and model.rgb == (255, 0, 255)
    assert model.set_channel(1, 255) and model.hex == "#FFFFFF"
    assert model.set_channel(0, 0) and model.rgb == (0, 255, 255)


def test_invalid_hex_keeps_the_last_valid_color():
    model = ColorModel((10, 20, 30))
    seen = []
    model.subscribe(lambda m: seen.append(m.hex))
    assert not model.set_hex("#12")
    assert not model.set_hex("zzzzzz")
    assert model.hex == "#0A141E" and seen == []
    assert model.set_hex("ff8800")
    assert model.hex == "#FF8800" and seen == ["#FF8800"]


def test_hsv_selector_and_rgb_agree():
    model = ColorModel((0, 0, 0))
    model.set_hsv(0.0, 1.0, 1.0)
    assert model.rgb == (255, 0, 0)
    model.set_hsv(1 / 3, 1.0, 1.0)
    assert model.rgb == (0, 255, 0)
    model.set_hsv(2 / 3, 1.0, 0.5)
    assert model.rgb == (0, 0, 128)


def test_hue_is_kept_for_grey_and_black():
    model = ColorModel((255, 0, 0))
    model.set_hsv(0.6, 1.0, 1.0)
    model.set_rgb((128, 128, 128))  # grey: no hue of its own
    assert model.hsv[0] == pytest.approx(0.6)
    model.set_hsv(0.6, 0.8, 1.0)
    model.set_rgb((0, 0, 0))  # black: no hue nor saturation
    assert model.hsv[:2] == pytest.approx((0.6, 0.8))


def test_listeners_echoing_the_value_do_not_loop():
    """The controls write back what they display; that must not notify again."""
    model = ColorModel((1, 2, 3))
    notifications = []

    def control(m):
        notifications.append(m.rgb)
        m.set_rgb(m.rgb)  # spin boxes
        m.set_hex(m.hex)  # HEX field
        m.set_hsv(*m.hsv)  # selector

    for _ in range(3):
        model.subscribe(control)
    model.set_rgb((200, 100, 50))
    assert notifications == [(200, 100, 50)] * 3
