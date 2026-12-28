"""Camera geometry for archival photo shots (Dec 28 2026). Pure functions, shared by the gate check (pipeline/archival_check.py) and the renderer
(archival/render.py) so the check and the picture can never disagree about what is in frame.

A shot is one real photo with a slow camera move:
  {"from_line": 4, "photo": "P02", "mode": "cover"|"contain", "subject": "Gandhi", "box": [x0, y0, x1, y1],   # box = the subject, 0-1 of the photo
   "focus": [fx, fy], "focus_end": [fx, fy] (optional), "zoom": [z0, z1]}                                     # focus = centre of the view, 0-1

cover   fills the 9:16 frame with a crop of the photo (a wide photo shows a narrow slice, so the camera glides along it).
contain fits the whole photo width and fills the rest with a blurred, darkened copy (so a wide group stays whole).
"""
OUT_W, OUT_H = 720, 1280
RATIO = 9 / 16          # width / height of the frame
MARGIN = 0.03           # the subject box must sit this far (of the view) inside the frame edge
MIN_SUBJECT = 0.22      # the subject must fill at least this share of the view's width or height
MAX_ZOOM = 2.6


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def view_rect(pw, ph, mode, focus, zoom):
    """The part of the photo (pixels, floats) the camera sees. For `contain` it can be taller than the photo (blurred bars fill the rest)."""
    if mode == "contain":
        bw, bh = pw, pw / RATIO
    else:
        bh = min(ph, pw / RATIO)
        bw = bh * RATIO
    w, h = bw / zoom, bh / zoom
    cx, cy = focus[0] * pw, focus[1] * ph
    cx = min(max(cx, w / 2), pw - w / 2) if w < pw else pw / 2
    cy = min(max(cy, h / 2), ph - h / 2) if h < ph else ph / 2
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def pose(shot, u):
    """(focus, zoom) at progress u (0-1) through the shot."""
    z0, z1 = (shot.get("zoom") or [1.0, 1.0])[:2]
    f0 = shot.get("focus") or [0.5, 0.5]
    f1 = shot.get("focus_end") or f0
    e = ease(u)
    return [f0[0] + (f1[0] - f0[0]) * e, f0[1] + (f1[1] - f0[1]) * e], z0 + (z1 - z0) * e


def subject_problems(shot, size):
    """Why the subject box would not read in this shot (empty list = fine). `size` = photo (w, h) in pixels."""
    pw, ph = size
    box = shot.get("box")
    msgs = []
    if not (isinstance(box, list) and len(box) == 4 and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
        return ["`box` must be [x0, y0, x1, y1] of the subject as 0-1 of the photo"]
    mode = shot.get("mode", "cover")
    if mode not in ("cover", "contain"):
        return [f"`mode` must be cover or contain, not {mode!r}"]
    z = shot.get("zoom") or [1.0, 1.0]
    if not (isinstance(z, list) and len(z) == 2 and all(isinstance(v, (int, float)) and 1.0 <= v <= MAX_ZOOM for v in z)):
        return [f"`zoom` must be [start, end], each 1.0-{MAX_ZOOM}"]
    for key in ("focus", "focus_end"):
        f = shot.get(key)
        if f is not None and not (isinstance(f, list) and len(f) == 2 and all(0 <= v <= 1 for v in f)):
            return [f"`{key}` must be [x, y], 0-1 of the photo"]
    bx0, by0, bx1, by1 = box[0] * pw, box[1] * ph, box[2] * pw, box[3] * ph
    for u in (0.0, 0.25, 0.5, 0.75, 1.0):
        f, zz = pose(shot, u)
        x0, y0, x1, y1 = view_rect(pw, ph, mode, f, zz)
        w, h = x1 - x0, y1 - y0
        if bx0 < x0 + MARGIN * w or bx1 > x1 - MARGIN * w or by0 < y0 + MARGIN * h or by1 > y1 - MARGIN * h:
            msgs.append(f"subject '{shot.get('subject')}' is cut off or at the edge {int(u * 100)}% through the shot (move `focus`/`zoom`)")
            break
    f, zz = pose(shot, 0.5)
    x0, y0, x1, y1 = view_rect(pw, ph, mode, f, zz)
    share = max((bx1 - bx0) / (x1 - x0), (by1 - by0) / (y1 - y0))
    if share < MIN_SUBJECT:
        msgs.append(f"subject '{shot.get('subject')}' fills only {share:.0%} of the frame (needs {MIN_SUBJECT:.0%}+): zoom in or choose a closer photo")
    return msgs
