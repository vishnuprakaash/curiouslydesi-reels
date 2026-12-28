"""Which scenes have real footage behind them, and in which file (Dec 28 2026). One table for every footage kind, so a new kind is one line here
and not a new `if` in every check:  `"bg": "blender"` -> bl_base.mp4 (3D, blender3d/), `"bg": "archival"` -> ar_base.mp4 (real photos, archival/).
Both files are 720x1280 at 24 fps with exactly round((voice + 1 s) * 24) frames, black where the kind is not used, and are laid under the same
captions, hook and overlays by pipeline/render.py."""
KINDS = {"blender": "bl_base.mp4", "archival": "ar_base.mp4"}


def kind(scene):
    """The footage kind of a scene, or None (map / studio / graphic scenes)."""
    b = scene.get("bg")
    return b if b in KINDS else None


def file_of(k):
    return KINDS[k]


def lines_of(spec, k):
    """Set of line numbers shown by footage of kind k."""
    n = len(spec["lines"])
    sc = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    out = set()
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", n)) if i + 1 < len(sc) else n
        if kind(s) == k:
            out |= set(range(a, min(b, n)))
    return out


def any_footage(spec):
    return any(kind(s) for s in spec.get("scenes") or [])
