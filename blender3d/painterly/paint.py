"""Painterly post for Blender frames: python paint.py IN_DIR OUT_DIR MODE   (MODE: kuw | water | oil)"""
import sys, os, glob, numpy as np, cv2
rng = np.random.default_rng(3)

def kuwahara(img, r):
    """Classic 4-sector Kuwahara: each pixel takes the mean of the calmest quadrant around it. Keeps edges, flattens detail into strokes."""
    f = img.astype(np.float32)
    k = (r + 1, r + 1)
    outs, vars_ = [], []
    for dx, dy in ((0, 0), (r, 0), (0, r), (r, r)):
        M = np.float32([[1, 0, dx - r // 2 * 0 - 0], [0, 1, dy]])
        # shift so quadrant window sits in each of the 4 directions
        sx, sy = (dx and 1 or -1) * (r // 2 + 1) * 0, 0
        m = cv2.boxFilter(f, -1, k, borderType=cv2.BORDER_REFLECT)
        m2 = cv2.boxFilter(f * f, -1, k, borderType=cv2.BORDER_REFLECT)
        shx = r // 2 + (0 if dx else 0)
        tx = (r // 2 + 1) * (1 if dx else -1)
        ty = (r // 2 + 1) * (1 if dy else -1)
        T = np.float32([[1, 0, -tx], [0, 1, -ty]])
        h, w = f.shape[:2]
        m = cv2.warpAffine(m, T, (w, h), borderMode=cv2.BORDER_REFLECT)
        m2 = cv2.warpAffine(m2, T, (w, h), borderMode=cv2.BORDER_REFLECT)
        v = (m2 - m * m).sum(2)
        outs.append(m); vars_.append(v)
    outs = np.stack(outs); vars_ = np.stack(vars_)
    idx = vars_.argmin(0)
    return np.take_along_axis(outs, idx[None, ..., None], 0)[0]

def paper(h, w):
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    g = cv2.GaussianBlur(n, (0, 0), 1.2) * 0.6 + cv2.GaussianBlur(n, (0, 0), 4) * 2.2
    return g / g.std()

def grade(im):
    """gentle film grade: lift blacks, warm highlights, slight desaturation"""
    f = im.astype(np.float32) / 255
    f = 0.04 + f * 0.94
    f[..., 2] *= 1.03; f[..., 0] *= 0.97
    g = f.mean(2, keepdims=True); f = g + (f - g) * 1.05
    return np.clip(f, 0, 1)

def edges(gray):
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0); gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    e = np.sqrt(gx * gx + gy * gy)
    return np.clip(e / (np.percentile(e, 99) + 1e-6), 0, 1)

def paint(bgr, mode, P):
    h, w = bgr.shape[:2]
    a = cv2.bilateralFilter(bgr, 7, 40, 5)
    if mode == "kuw":
        a = kuwahara(a, 6)
        a = cv2.edgePreservingFilter(a, flags=1, sigma_s=40, sigma_r=0.3)
    elif mode == "oil":
        a = kuwahara(kuwahara(a, 5), 7)
    else:  # water: mean-shift flatten, soft edges bleed
        a = cv2.pyrMeanShiftFiltering(a, 9, 22)
        a = cv2.edgePreservingFilter(a, flags=1, sigma_s=30, sigma_r=0.4)
    f = grade(a)
    gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    e = cv2.GaussianBlur(edges(cv2.GaussianBlur(gray, (0, 0), 1.5)), (0, 0), 0.8)
    amt = 0.35 if mode != "water" else 0.22
    f = f * (1 - amt * e[..., None])          # ink-ish edge darkening
    pg = P[:h, :w, None]
    if mode == "water":
        f = f * (1 + 0.045 * pg) + 0.015                      # paper tooth
        f = f + (1 - f) * 0.05 * np.clip(pg, 0, 2)            # pigment pooling lighter flecks
    else:
        f = f * (1 + 0.035 * pg)
    return (np.clip(f, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    src, dst, mode = sys.argv[1:4]
    os.makedirs(dst, exist_ok=True)
    fr = sorted(glob.glob(os.path.join(src, "*.png")))
    im0 = cv2.imread(fr[0]); P = paper(*im0.shape[:2])
    # temporal denoise of Cycles noise first (5 frame window), so the paint does not boil
    imgs = [cv2.imread(p) for p in fr]
    for i, p in enumerate(fr):
        lo, hi = max(0, i - 2), min(len(fr), i + 3)
        c = i - lo
        win = imgs[lo:hi]
        if len(win) < 5:
            win = (win + [win[-1]] * 5)[:5] if lo == 0 else ([win[0]] * 5 + win)[-5:]; c = 2
        d = cv2.fastNlMeansDenoisingColoredMulti(win, c, 5, 3, 3, 7, 15)
        cv2.imwrite(os.path.join(dst, os.path.basename(p)), paint(d, mode, P))
