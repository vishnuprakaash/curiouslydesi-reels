// Cutaway for "So it doesn't sit on top like paint. It stains the nail itself, and soap can't lift it."
// Two fingertips side by side under soap. Left: a stripe of red enamel (sits on top). Right: the election-ink stripe (stains the nail).
// Lather sweeps down both and rinses away: the enamel goes with it, the ink stays. Cues: paint (enamel appears), soap (lather arrives),
// lift (rinsing starts), all in seconds from the start of the shot.
#include "macro.hpp"

struct Bub { float x, y, r, j, h; };

int main(int argc, char** argv) {
  Args A = parse(argc, argv);
  const float tPaint = A.cuef("paint", 0.7f), tSoap = A.cuef("soap", 2.9f);
  const float tLift = std::max(A.cuef("lift", 0.f), tSoap + A.cuef("hold", 0.95f));   // the rinse starts once the lather has covered both fingers
  Finger Fp, Fi; Fp.ox = -0.98f; Fp.oy = 0.10f; Fp.seed = 3; Fi.ox = 0.98f; Fi.seed = 8;
  Fp.skin = Fp.skin * V3{1.04f, 1.02f, 1.0f};
  const float yTopFoam = 3.4f, speedIn = 8.5f, speedOut = 8.f;
  std::vector<Bub> bubs;
  for (int i = 0; i < 1800; i++) {
    Bub b; b.x = (hash2(i, 1, 11) - 0.5f) * 5.4f; b.y = -3.9f + 7.6f * hash2(i, 2, 11);
    b.r = 0.045f + 0.20f * std::pow(hash2(i, 3, 11), 2.4f); b.j = hash2(i, 4, 11); b.h = hash2(i, 5, 11);
    bubs.push_back(b);
  }
  std::sort(bubs.begin(), bubs.end(), [](const Bub& a, const Bub& b) { return a.r > b.r; });
  Img im(A.W, A.H), base(A.W, A.H);
  for (int fr = 0; fr < A.N; fr++) {
    float t = (A.start + fr) / (float)A.FPS;
    float prog = clampf(t / 7.f);
    float viewW = mixf(4.15f, 3.55f, ease(prog)), viewH = viewW * A.H / A.W;
    float cx = mixf(0.f, 0.05f, prog), cy = mixf(-0.45f, -0.75f, ease(prog));
    float ang = mixf(2.5f, -1.5f, prog) * 3.14159265f / 180.f, ca = std::cos(ang), sa = std::sin(ang);
    Look Lk; Lk.sun = 1.f; Lk.L = norm(V3{-0.78f, 0.20f, 0.48f}); Lk.keyCol = V3{1.0f, 0.82f, 0.58f}; Lk.key = 2.1f;
    Lk.wet = smooth(tSoap, tSoap + 1.2f, t);
    Marks Mi; Mi.hasInk = true; Mi.ink.grow = 1.f; Mi.ink.spread = 1.f; Mi.inkDark = 1.f; Mi.inkWet = 0.f;
    Marks Mp; Mp.hasPaint = true; Mp.paint.grow = ease((t - tPaint) / 0.55f); Mp.paint.spread = 1.f;
    const float sc = viewW / A.W;
    parallel_rows(A.H, [&](int py) {
      for (int px = 0; px < A.W; px++) {
        V3 acc{0, 0, 0};
        for (int sy = 0; sy < 2; sy++) for (int sx = 0; sx < 2; sx++) {
          float u = ((px + 0.25f + 0.5f * sx) / A.W - 0.5f), v = -((py + 0.25f + 0.5f * sy) / A.H - 0.5f);
          float wx = u * viewW, wy = v * viewH;
          float x = cx + wx * ca - wy * sa, y = cy + wx * sa + wy * ca;
          V3 c; float q;
          float qmin = 9.f; bool hit = false;
          Marks mp = Mp; mp.paintKeep = 1.f - smooth(0.f, 0.7f, t - (tSoap + 0.3f + (yTopFoam - y) / speedIn + 0.25f * fbm(x * 5, y * 5, 2, 4)));
          if (shadeFinger(Fp, x - Fp.ox, y - Fp.oy, mp, Lk, &c, &q)) hit = true; else qmin = std::min(qmin, q);
          if (!hit) { if (shadeFinger(Fi, x - Fi.ox, y - Fi.oy, Mi, Lk, &c, &q)) hit = true; else qmin = std::min(qmin, q); }
          if (!hit) {
            c = background(u, v, t);
            c = c * (1.f - 0.60f * std::exp(-(qmin - 1.f) * 5.f));
          }
          acc = acc + c;
        }
        im.at(px, py) = acc * 0.25f;
      }
    });
    base.px = im.px;
    // lather: a white mass under the bubbles, then the bubbles themselves (big ones first)
    auto alive = [&](const Bub& b, float* grow, float* pop) {
      float ts = tSoap + (yTopFoam - b.y) / speedIn + b.j * 0.12f;
      float tr = tLift + (yTopFoam - b.y) / speedOut + b.h * 0.18f;
      *grow = ease((t - ts) / 0.16f); *pop = ease((t - tr) / 0.22f);
      return *grow > 0.001f && *pop < 0.999f;
    };
    for (int pass = 0; pass < 2; pass++) for (auto& b : bubs) {
      float g, p; if (!alive(b, &g, &p)) continue;
      float slide = p * 0.25f;                       // rinsing carries the foam down as it thins out
      float r = b.r * g * (1.f - p * 0.85f);
      float wx0 = b.x, wy0 = b.y - slide;
      // world -> screen
      float dx = wx0 - cx, dy = wy0 - cy;
      float lx = dx * ca + dy * sa, ly = -dx * sa + dy * ca;
      float spx = (lx / viewW + 0.5f) * A.W, spy = (-ly / viewH + 0.5f) * A.H, R = r / sc;
      if (R < 1.2f) continue;
      int x0 = std::max(0, (int)(spx - R - 1)), x1 = std::min(A.W - 1, (int)(spx + R + 1));
      int y0 = std::max(0, (int)(spy - R - 1)), y1 = std::min(A.H - 1, (int)(spy + R + 1));
      float fade = 1.f - p;
      for (int yy = y0; yy <= y1; yy++) for (int xx = x0; xx <= x1; xx++) {
        float ex = (xx + 0.5f - spx) / R, ey = (yy + 0.5f - spy) / R, r2 = ex * ex + ey * ey;
        if (r2 >= 1.f) continue;
        V3& dst = im.at(xx, yy);
        if (pass == 0) {   // lather body
          float a = 0.55f * (1.f - r2) * fade * smooth(0.f, 0.08f, g);
          dst = mix(dst, V3{0.50f, 0.52f, 0.56f}, clampf(a * 0.9f));
          continue;
        }
        float nz = std::sqrt(1.f - r2);
        V3 refr = base.sample(xx - ex * R * 0.38f, yy - ey * R * 0.38f);
        float fres = std::pow(1.f - nz, 3.f);
        float hue = b.h * 6.28f + nz * 5.f;
        V3 film = V3{0.5f + 0.5f * std::cos(hue), 0.5f + 0.5f * std::cos(hue + 2.1f), 0.5f + 0.5f * std::cos(hue + 4.2f)};
        V3 body = mix(refr * 0.55f, V3{0.62f, 0.64f, 0.68f}, 0.50f);
        V3 col = body + V3{0.85f, 0.90f, 1.0f} * fres * 0.9f + film * fres * 0.45f;
        float hl = std::exp(-((ex + 0.38f) * (ex + 0.38f) * 18.f + (ey + 0.40f) * (ey + 0.40f) * 14.f)) * 1.5f
                 + std::exp(-((ex - 0.35f) * (ex - 0.35f) * 30.f + (ey - 0.42f) * (ey - 0.42f) * 30.f)) * 0.35f;
        col = col + V3{1, 1, 1} * hl;
        float a = clampf((0.42f + 0.45f * fres) * fade);
        dst = mix(dst, col, a);
      }
    }
    for (int py = 0; py < A.H; py++) for (int px = 0; px < A.W; px++) {
      float u = px / (float)A.W - 0.5f, v = py / (float)A.H - 0.5f;
      im.at(px, py) = im.at(px, py) * (1.f - 0.55f * smooth(0.25f, 0.85f, std::sqrt(u * u * 1.3f + v * v * 0.6f)));
    }
    write_frame(im, A.start + fr);
    if (fr == 0) fprintf(stderr, "nail_wash %dx%d fps %d frames %d\n", A.W, A.H, A.FPS, A.N);
  }
  return 0;
}
