"""Pure tests for reframe focus keyframes."""
from __future__ import annotations

import pytest

from workshop_video_brain.edit_mcp.pipelines.reframe_keyframes import (
    FocusKey,
    crop_filter_keyframed,
    focus_at,
    focus_expression,
    parse_focus_keyframes,
)


def test_01_parse_json_string_sorted():
    raw = '[{"t": 2, "x": 0.8, "y": 0.9}, {"t": 0, "x": 0.2, "y": 0.1}]'
    expected = (FocusKey(0, 0.2, 0.1), FocusKey(2, 0.8, 0.9))
    assert parse_focus_keyframes(raw) == expected
    assert parse_focus_keyframes([{"t": 0, "x": 0.2, "y": 0.1}, {"t": 2, "x": 0.8, "y": 0.9}]) == expected


def test_02_parse_defaults():
    key, = parse_focus_keyframes('[{"t": 1}]')
    assert key.x == 0.5 and key.y == 0.5


def test_03_parse_rejects_bad_input():
    cases = ["not json", "{}", "[]", [1], [{"x": 0.1}], [{"t": -1}], [{"t": 0, "x": 1.5}],
             [{"t": 0, "y": -0.1}], [{"t": True}], [{"t": float("nan")}], [{"t": 0}, {"t": 0}],
             [{"t": t} for t in range(65)]]
    for raw in cases:
        with pytest.raises(ValueError):
            parse_focus_keyframes(raw)


def test_04_parse_accepts_64():
    assert len(parse_focus_keyframes([{"t": t} for t in range(64)])) == 64


def test_05_focus_at_interpolates():
    keys = (FocusKey(0, 0.2, 0.4), FocusKey(2, 0.6, 0.8))
    assert focus_at(keys, 1) == pytest.approx((0.4, 0.6))


def test_06_focus_at_holds_outside():
    keys = (FocusKey(0, 0.2, 0.4), FocusKey(2, 0.6, 0.8))
    assert focus_at(keys, -5) == (0.2, 0.4)
    assert focus_at(keys, 99) == (0.6, 0.8)


def test_07_single_key_constant():
    assert focus_at((FocusKey(3, 0.7, 0.1),), -100) == (0.7, 0.1)


def test_08_expression_exact():
    assert focus_expression([(0.0, 0.25), (2.0, 0.75)]) == (
        r"if(lt(t\,0.000000)\,0.250000\,if(lt(t\,2.000000)\,0.250000+(0.500000)*(t-0.000000)/2.000000\,0.750000))"
    )


def test_09_expression_single_point():
    assert focus_expression([(0.0, 0.5)]) == "0.500000"


def test_10_expression_matches_focus_at():
    keys = (FocusKey(0, 0.1, 0.5), FocusKey(1, 0.5, 0.5), FocusKey(3, 0.9, 0.5))
    expression = focus_expression([(key.t, key.x) for key in keys]).replace(r"\,", ",").replace("if(", "if_(")

    def evaluate(t):
        def lt(a, b):
            return a < b

        def if_(condition, yes, no):
            return yes if condition else no

        return eval(expression, {"__builtins__": {}}, {"t": t, "lt": lt, "if_": if_})

    for t in (0, 0.5, 1, 2, 3, 4):
        assert evaluate(t) == pytest.approx(focus_at(keys, t)[0], abs=1e-6)


def test_11_crop_filter_exact():
    assert crop_filter_keyframed(1920, 1080, 1080, 1920, (FocusKey(0, 0.5, 0.5),)) == (
        "crop=606:1080:'clip((0.500000)*1920-606/2\\,0\\,1314)':"
        "'clip((0.500000)*1080-1080/2\\,0\\,0)',scale=1080:1920,setsar=1"
    )


def test_12_crop_filter_commas_escaped():
    result = crop_filter_keyframed(1920, 1080, 1080, 1920,
                                   (FocusKey(0, 0.2, 0.5), FocusKey(2, 0.8, 0.5)))
    crop = result.removeprefix("crop=").split(",scale=")[0].replace(r"\,", "")
    assert "," not in crop
    assert "scale=1080:1920,setsar=1" in result
