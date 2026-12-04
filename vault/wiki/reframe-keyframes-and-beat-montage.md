# Reframe keyframes and beat montage

## Keyframed focus

`media_reframe` accepts `focus_keyframes` as JSON points such as:

```json
[{"t": 0, "x": 0.3, "y": 0.5}, {"t": 4, "x": 0.7, "y": 0.5}]
```

`t` is seconds from the start of the rendered window. `x` and `y` are normalized
0–1 focus coordinates. Points are manually supplied and linearly interpolated.
`smart` with keyframes is treated as crop; automatic tracking is not implemented.

Verified ffmpeg behavior: `crop` evaluates its `x` and `y` expressions per frame.
When the input is seeked with `-ss` before `-i`, `t` starts at 0 at that seek.
Commas inside expressions must be escaped as `\,` in the filter string.

## Social source inference

`media_render_social_clips` uses a manifest-named source file when available, or
the sole direct video in `media/raw`. With multiple candidates, `source` must be
provided; ambiguity is an error. A manifest naming a folder does not identify a
source file. Keyframes are not accepted by this tool.

## Beat montage

`media_beat_montage` plans up to 60 segments with a 0.25-second minimum segment.
Beats may be supplied or detected. A supplied total sets the end time, extending
the last segment when needed. Source choices rotate by segment index; each source
advances its own cursor and wraps to zero when the next segment will not fit.

The tool renders a media file, not a Kdenlive timeline. Source audio is dropped;
the supplied music is the output audio. Real-ffmpeg proof is in
`tests/integration/test_media_beat_montage.py`; real-music beat detection was not
verified.
