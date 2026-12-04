"""Pure parsing and filter-expression helpers for moving reframe focus."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass

from workshop_video_brain.edit_mcp.pipelines.reframe import crop_box

MAX_FOCUS_KEYFRAMES = 64


@dataclass(frozen=True, slots=True)
class FocusKey:
    """A focus position at seconds from the start of a rendered window."""

    t: float
    x: float
    y: float


def parse_focus_keyframes(raw: str | list) -> tuple[FocusKey, ...]:
    """Parse, validate, and sort JSON focus keys."""
    if isinstance(raw, str):
        try:
            values = json.loads(raw)
        except (json.JSONDecodeError, TypeError) as exc:
            raise ValueError("focus keyframes: invalid JSON") from exc
    else:
        values = raw
    if not isinstance(values, list):
        raise ValueError("focus keyframes: expected a list")
    if not values:
        raise ValueError("focus keyframes: list must not be empty")
    if len(values) > MAX_FOCUS_KEYFRAMES:
        raise ValueError(f"focus keyframes: at most {MAX_FOCUS_KEYFRAMES} items are allowed")

    keys: list[FocusKey] = []
    for index, item in enumerate(values):
        prefix = f"focus keyframe item {index}"
        if not isinstance(item, dict):
            raise ValueError(f"{prefix} must be an object")
        if "t" not in item:
            raise ValueError(f"{prefix} is missing t")
        coordinates: list[float] = []
        for name, default in (("t", None), ("x", 0.5), ("y", 0.5)):
            value = item.get(name, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{prefix} {name} must be a number")
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"{prefix} {name} must be finite")
            if name == "t" and number < 0:
                raise ValueError(f"{prefix} t must be at least 0")
            if name in ("x", "y") and not 0 <= number <= 1:
                raise ValueError(f"{prefix} {name} must be between 0 and 1")
            coordinates.append(number)
        keys.append(FocusKey(*coordinates))

    keys.sort(key=lambda key: key.t)
    for index in range(1, len(keys)):
        if keys[index - 1].t == keys[index].t:
            raise ValueError(f"focus keyframe item {index} has duplicate t")
    return tuple(keys)


def focus_at(keys: tuple[FocusKey, ...], t: float) -> tuple[float, float]:
    """Interpolate the focus at t, holding the nearest endpoint outside the keys."""
    if t <= keys[0].t:
        return keys[0].x, keys[0].y
    if t >= keys[-1].t:
        return keys[-1].x, keys[-1].y
    for left, right in zip(keys, keys[1:]):
        if t <= right.t:
            fraction = (t - left.t) / (right.t - left.t)
            return (left.x + (right.x - left.x) * fraction,
                    left.y + (right.y - left.y) * fraction)
    return keys[-1].x, keys[-1].y


def focus_expression(points: list[tuple[float, float]]) -> str:
    """Build an ffmpeg piecewise-linear expression in the variable t."""
    if not points:
        raise ValueError("focus expression points must not be empty")
    ordered = sorted(points, key=lambda point: point[0])
    if len(ordered) == 1:
        return f"{ordered[0][1]:.6f}"
    inner = f"{ordered[-1][1]:.6f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(ordered, ordered[1:]))):
        inner = (f"if(lt(t,{t1:.6f}),{v0:.6f}+({v1 - v0:.6f})*"
                 f"(t-{t0:.6f})/{t1 - t0:.6f},{inner})")
    t_first, v_first = ordered[0]
    inner = f"if(lt(t,{t_first:.6f}),{v_first:.6f},{inner})"
    return inner.replace(",", r"\,")


def crop_filter_keyframed(src_w: int, src_h: int, out_w: int, out_h: int,
                          keys: tuple[FocusKey, ...]) -> str:
    """Build a crop and scale filter whose crop origin follows focus keys."""
    _x, _y, width, height = crop_box(src_w, src_h, out_w, out_h)
    x_expr = focus_expression([(key.t, key.x) for key in keys])
    y_expr = focus_expression([(key.t, key.y) for key in keys])
    return (f"crop={width}:{height}:'clip(({x_expr})*{src_w}-{width}/2\\,0\\,{src_w - width})':"
            f"'clip(({y_expr})*{src_h}-{height}/2\\,0\\,{src_h - height})',"
            f"scale={out_w}:{out_h},setsar=1")
