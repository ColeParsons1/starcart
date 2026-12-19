"""Animated time-lapse page: a sequence of sky charts with playback controls.

Each frame is a full chart SVG from :func:`starcart.chart.render_chart_svg`;
the page shows one at a time with play/pause, a time slider and
step buttons (plain JavaScript, no external files).
"""

import html as html_lib
from datetime import timedelta

from . import chart

__all__ = ["render_timelapse_html"]


def render_timelapse_html(lat, lon, start_utc, frames=24, step_minutes=30,
                          size=640, tz_offset_hours=0.0, title=None, **options):
    """Return ``(html, infos)`` for ``frames`` charts ``step_minutes`` apart.

    ``tz_offset_hours`` is only used to print local times on the frames.
    Extra keyword options are passed to :func:`chart.render_chart_svg`.
    """
    if frames < 2 or frames > 200:
        raise ValueError("frames must be between 2 and 200")
    if step_minutes <= 0:
        raise ValueError("step_minutes must be positive")
    svgs, infos, stamps = [], [], []
    for k in range(frames):
        utc = start_utc + timedelta(minutes=k * step_minutes)
        svg, info = chart.render_chart_svg(lat, lon, utc, size=size, **options)
        local = utc + timedelta(hours=tz_offset_hours)
        svgs.append(svg)
        infos.append(info)
        stamps.append("%s local (%s UTC) &middot; %s"
                      % (local.strftime("%Y-%m-%d %H:%M"), utc.strftime("%H:%M"),
                         info["twilight"]))
    title = html_lib.escape(title or "Starcart time-lapse")
    frame_divs = "\n".join(
        '<div class="frame"%s data-stamp="%s">%s</div>'
        % ("" if k == 0 else ' hidden', stamps[k], svg)
        for k, svg in enumerate(svgs))
    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ background: #0b0f1d; color: #d7deee; font-family: Georgia, "Times New Roman", serif;
         margin: 0 auto; max-width: {size}px; padding: 18px 14px 40px; text-align: center; }}
  h1 {{ font-size: 1.4rem; margin: 0 0 4px; }}
  .meta {{ color: #8d99b8; font-size: 0.9rem; margin: 6px 0 10px; min-height: 1.2em; }}
  .controls {{ display: flex; gap: 8px; align-items: center; justify-content: center; margin: 10px 0; }}
  button {{ background: #1b2440; color: #d7deee; border: 1px solid #34406a; border-radius: 4px;
           padding: 4px 12px; font: inherit; cursor: pointer; }}
  input[type=range] {{ flex: 1; }}
  .frame[hidden] {{ display: none; }}
</style>
</head>
<body>
<h1>{title}</h1>
<p class="meta">Latitude {lat:.4f}&#176;, longitude {lon:.4f}&#176; &middot; {n} frames, {step} min apart</p>
<div class="controls">
  <button id="prev" title="previous frame">&#9664;</button>
  <button id="play">Play</button>
  <button id="next" title="next frame">&#9654;</button>
  <input id="slider" type="range" min="0" max="{last}" value="0" aria-label="frame">
</div>
<p class="meta" id="stamp"></p>
{frames}
<script>
(function () {{
  var frames = document.querySelectorAll(".frame");
  var slider = document.getElementById("slider");
  var stamp = document.getElementById("stamp");
  var play = document.getElementById("play");
  var current = 0, timer = null;
  function show(i) {{
    current = (i + frames.length) % frames.length;
    for (var k = 0; k < frames.length; k++) frames[k].hidden = (k !== current);
    slider.value = current;
    stamp.innerHTML = frames[current].getAttribute("data-stamp");
  }}
  function toggle() {{
    if (timer) {{ clearInterval(timer); timer = null; play.textContent = "Play"; }}
    else {{ timer = setInterval(function () {{ show(current + 1); }}, 400); play.textContent = "Pause"; }}
  }}
  play.addEventListener("click", toggle);
  document.getElementById("prev").addEventListener("click", function () {{ show(current - 1); }});
  document.getElementById("next").addEventListener("click", function () {{ show(current + 1); }});
  slider.addEventListener("input", function () {{ show(parseInt(slider.value, 10)); }});
  document.addEventListener("keydown", function (e) {{
    if (e.key === "ArrowRight") show(current + 1);
    else if (e.key === "ArrowLeft") show(current - 1);
    else if (e.key === " ") {{ e.preventDefault(); toggle(); }}
  }});
  window.starcartTimelapse = {{ show: show, count: frames.length,
                               current: function () {{ return current; }} }};
  show(0);
}})();
</script>
</body>
</html>
""".format(title=title, size=size, lat=lat, lon=lon, n=frames, step="%g" % step_minutes,
           last=frames - 1, frames=frame_divs)
    return page, infos
