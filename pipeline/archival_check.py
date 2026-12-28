"""Archival photo rules (Dec 28 2026), run by pipeline/gate.py for every spec that has `bg: "archival"` scenes or an `archival` block,
and again by archival/render.py once the real photos are downloaded (licence, size). Renderer-independent: it reads the shot list.

  archival: {"photos": [{"id","commons":"File:...","size":[w,h],"what","reads_as"}],      # or "url" + "credit" + "license" for a non-Commons archive
             "shots":  [{"from_line","photo","mode","subject","box","focus","focus_end","zoom"}]}
What it enforces (each one a way an archival reel goes wrong):
  - every photo names its source, its real pixel size and what a viewer SEES in it (`reads_as`): the named-thing check counts only that;
  - every archival scene has a shot starting on its first line, and no shot sits outside an archival scene;
  - the subject box is inside the frame during the whole move and big enough to read (archival/geometry.py, same maths as the renderer);
  - the same photo is never held for three shots in a row (a slideshow of one picture);
  - credit: the caption names Wikimedia Commons when any photo comes from it.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from archival import geometry
import footage

FREE_LICENCE = r"public domain|^pd\b|^pd-|cc0|cc[- ]by(?!.*\bnc\b)(?!.*\bnd\b)"


def spec_problems(spec):
    errs = []
    A = spec.get("archival")
    lines = footage.lines_of(spec, "archival")
    scenes = sorted([s for s in spec.get("scenes") or [] if footage.kind(s) == "archival"], key=lambda s: s.get("from_line", 0))
    if not A:
        return ["a scene has `\"bg\": \"archival\"` but the spec has no `archival` block (photos + shots)"] if scenes else []
    if not scenes:
        errs.append("the spec has an `archival` block but no scene with `\"bg\": \"archival\"`: nothing would show the photos")
    photos = {}
    for p in A.get("photos") or []:
        pid = p.get("id")
        if not pid or pid in photos:
            errs.append(f"archival photo id {pid!r} is missing or repeated")
            continue
        photos[pid] = p
        src = str(p.get("commons") or "")
        if src:
            if not src.startswith("File:"):
                errs.append(f"photo {pid}: `commons` must be a Commons file title starting with 'File:'")
        elif not (p.get("url") and p.get("credit") and p.get("license")):
            errs.append(f"photo {pid}: needs `commons` (a File: title) or `url` + `credit` + `license` (its archive's record)")
        sz = p.get("size")
        if not (isinstance(sz, list) and len(sz) == 2 and all(isinstance(v, int) and v >= 600 for v in sz)):
            errs.append(f"photo {pid}: `size` [width, height] in pixels is missing or under 600 px (too small for a 1080x1920 reel)")
        if len(str(p.get("reads_as", "")).strip()) < 15:
            errs.append(f"photo {pid}: `reads_as` (15+ characters) must say what a viewer actually sees in the photo")
        if len(str(p.get("what", "")).strip()) < 10:
            errs.append(f"photo {pid}: `what` (who/what/where/when, 10+ characters) is missing")
    shots = sorted(A.get("shots") or [], key=lambda s: s.get("from_line", 0))
    starts = set()
    for k, s in enumerate(shots):
        ln = s.get("from_line")
        if not isinstance(ln, int):
            errs.append(f"archival shot {k}: `from_line` must be a line number")
            continue
        starts.add(ln)
        if ln not in lines:
            errs.append(f"archival shot at line {ln} is not on a `bg: archival` scene, so it would never be seen")
        p = photos.get(s.get("photo"))
        if p is None:
            errs.append(f"archival shot at line {ln}: unknown photo {s.get('photo')!r}")
            continue
        if not str(s.get("subject", "")).strip():
            errs.append(f"archival shot at line {ln}: no `subject` (who or what in the photo the line is about)")
        if isinstance(p.get("size"), list) and len(p["size"]) == 2:
            errs += [f"archival shot at line {ln}: {m}" for m in geometry.subject_problems(s, tuple(p["size"]))]
    for k in range(2, len(shots)):
        if shots[k].get("photo") == shots[k - 1].get("photo") == shots[k - 2].get("photo"):
            errs.append(f"archival shots at lines {shots[k - 2].get('from_line')}, {shots[k - 1].get('from_line')}, {shots[k].get('from_line')}: the same photo three times in a row")
    for s in scenes:
        if int(s.get("from_line", 0)) not in starts:
            errs.append(f"the archival scene starting at line {s.get('from_line')} has no shot of its own (it would reuse a photo from a different line)")
    if any(str(p.get("commons") or "") for p in photos.values()) and "wikimedia commons" not in str(spec.get("caption", "")).lower():
        errs.append("credit: the caption must name Wikimedia Commons (e.g. 'Photos: Wikimedia Commons, public domain') when a photo comes from it")
    return errs


def fetched_problems(meta):
    """Checks after download. meta = {photo id: {license, size:[w,h], declared:[w,h], ok}}."""
    import re
    errs = []
    for pid, m in meta.items():
        if not re.search(FREE_LICENCE, str(m.get("license") or ""), re.I):
            errs.append(f"photo {pid}: licence {m.get('license')!r} is not public domain / CC0 / CC BY(-SA): it cannot be used")
        d, r = m.get("declared"), m.get("size")
        if d and r and (abs(d[0] - r[0]) > 0.02 * r[0] or abs(d[1] - r[1]) > 0.02 * r[1]):
            errs.append(f"photo {pid}: declared size {d} but the real file is {r}; the subject box was placed on a different picture")
    return errs
