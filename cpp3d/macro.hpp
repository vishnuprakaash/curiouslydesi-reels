// A fingertip seen from above, as a height field in finger units (1 unit is about 2 cm): skin, nail plate, nail folds, wrinkles,
// plus a small ink brush. Shared by the two election-ink cutaways. Looks are procedural; no images or models are loaded.
#pragma once
#include "common.hpp"

struct Finger {
  float ox = 0, oy = 0;               // placement of this finger in the scene
  float W = 0.80f, Z = 0.62f;         // half width, half thickness
  float y0 = -0.15f, tipY = 0.65f;    // where the tip rounding starts / ends (local y)
  int seed = 1;
  V3 skin{0.20f, 0.100f, 0.062f};       // medium brown skin (linear light)
  V3 nailC{0.29f, 0.165f, 0.145f};
};

// signed distance (negative inside) to the nail outline in local coordinates
static inline float nailSD(float x, float y) {
  const float cy = -0.30f, hx = 0.56f, hy = 0.66f;
  float r = y < cy ? 0.38f : 0.16f;
  float qx = std::fabs(x) - (hx - r), qy = std::fabs(y - cy) - (hy - r);
  float ox = std::max(qx, 0.f), oy = std::max(qy, 0.f);
  return std::sqrt(ox * ox + oy * oy) + std::min(std::max(qx, qy), 0.f) - r;
}

// q < 1 inside the finger silhouette
static inline float fq(const Finger& f, float x, float y) {
  float a = x / f.W, b = std::max(0.f, y - f.y0) / (f.tipY - f.y0);
  return a * a + b * b;
}

// bump of the surface in finger units: skin grain, creases, nail plate and the folds around it
static inline float surfaceH(const Finger& f, float x, float y, float* nailAmt = nullptr, float* foldAmt = nullptr) {
  float q = fq(f, x, y);
  float h = f.Z * std::sqrt(std::max(0.f, 1 - q));
  float sd = nailSD(x, y);
  float nail = smooth(0.0f, 0.05f, -sd);
  float fold = std::exp(-std::pow((sd - 0.085f) / 0.065f, 2.f)) * (y < -0.1f ? 1.f : smooth(0.35f, -0.1f, y)) * (1 - nail);
  float skinNoise = (fbm(x * 38 + f.seed * 7, y * 38, 3, f.seed) - 0.5f) * 0.010f
                  + (fbm(x * 9, y * 70 + f.seed, 2, f.seed + 9) - 0.5f) * 0.012f;
  float creases = 0.f;
  for (int k = 0; k < 4; k++) {  // knuckle creases: dark lines across the finger
    float yy = -2.05f - 0.17f * k + 0.02f * std::sin(x * 5 + k);
    creases -= 0.020f * std::exp(-std::pow((y - yy) / 0.028f, 2.f)) * smooth(0.95f, 0.5f, std::fabs(x) / f.W);
  }
  float knuckle = 0.07f * std::exp(-std::pow((y + 2.25f) / 0.35f, 2.f));
  h += nail * (0.050f - skinNoise * 0.92f) + fold * 0.034f + skinNoise * (1 - nail) + creases * (1 - nail) + knuckle;
  if (nailAmt) *nailAmt = nail;
  if (foldAmt) *foldAmt = fold;
  return h;
}

// ---- the ink brush ---------------------------------------------------------------------------------------------
struct Brush {
  bool on = false; V3 tip{0, 0, 0};  // contact point
  V3 dir = norm(V3{0.46f, 0.30f, 0.84f});  // from the tip back towards the handle
  float hAt(float x, float y, float* shade = nullptr) const {  // top surface height, or -1e9 outside
    if (!on) return -1e9f;
    float dxy = std::sqrt(dir.x * dir.x + dir.y * dir.y);
    float ux = dir.x / dxy, uy = dir.y / dxy;
    float px = x - tip.x, py = y - tip.y;
    float u = px * ux + py * uy, v = -px * uy + py * ux;
    float s = u / dxy;
    if (s < 0 || s > 7.f) return -1e9f;
    float r;  // radius along the brush: fine bristle tip, fat belly, ferrule, long handle
    if (s < 0.50f) r = mixf(0.010f, 0.080f, std::pow(s / 0.50f, 0.8f));
    else if (s < 0.62f) r = 0.080f;
    else if (s < 1.15f) r = 0.088f;
    else r = mixf(0.080f, 0.060f, (s - 1.15f) / 5.8f);
    if (std::fabs(v) >= r) return -1e9f;
    if (shade) *shade = s;
    return tip.z + s * dir.z + std::sqrt(r * r - v * v);
  }
};
static inline V3 brushColor(float s) {
  if (s < 0.50f) return {0.045f, 0.012f, 0.060f};                       // bristles loaded with violet ink
  if (s < 0.62f) return {0.08f, 0.07f, 0.07f};
  if (s < 1.15f) return {0.55f, 0.56f, 0.58f};                          // steel ferrule
  return {0.30f, 0.07f, 0.04f};                                          // lacquered handle
}

// ---- ink along the nail ----------------------------------------------------------------------------------------
struct Stripe {
  float hw = 0.135f;                 // half width
  float yTop = 0.33f, yBot = -1.0f;   // painted from the free edge down to the cuticle (how voters are inked)
  float grow = 1.f;                   // 0..1 how far the brush has got
  float spread = 0.f;                 // slow sideways stain 0..1
  float yTip() const { return mixf(yTop, yBot, grow); }
};
// coverage 0..1 of the ink stripe at a point (soft ragged edge), with a stain that creeps onto the skin around the cuticle
static inline float inkCover(const Stripe& s, float x, float y, int seed, float* wetEdge = nullptr) {
  float rag = (fbm(x * 22 + seed, y * 6, 2, seed) - 0.5f) * 0.05f;
  float hw = s.hw + 0.02f * s.spread + rag;
  float dx = std::fabs(x) - hw;
  float cov = 1 - smooth(-0.012f, 0.020f, dx);
  float yt = s.yTip(), yb = s.yTop;
  float capB = smooth(yt - 0.03f, yt + 0.03f, y);                   // bristle end that is still being dragged
  float capT = 1 - smooth(yb - 0.005f, yb + 0.035f, y);             // free edge end
  float c = cov * capB * (1 - capT * 0.0f);
  { float tz = clampf((y - (yb - 0.10f)) / 0.10f); float taper = 1.f - 0.55f * tz * tz; c *= clampf(1 - (std::fabs(x) - hw * taper) / 0.03f); }
  if (y > yb) c *= 1 - smooth(yb - 0.01f, yb + 0.04f, y);
  if (wetEdge) *wetEdge = smooth(yt - 0.03f, yt + 0.25f, y) * 0.0f + (1 - smooth(0.f, 0.22f, y - yt));  // freshest paint near the brush
  return clampf(c);
}

// ---- lighting + material ---------------------------------------------------------------------------------------
struct Look {
  V3 L = norm(V3{-0.55f, 0.50f, 0.66f});   // direction to the key light
  V3 keyCol{1.0f, 0.93f, 0.82f}; float key = 1.5f;
  V3 fillCol{0.55f, 0.65f, 0.85f}; float fill = 0.40f;
  float sun = 0.f;                         // 0..1: window light turns into low warm sun (light cue)
  float wet = 0.f;                         // water film on everything
};
struct Marks {                             // what has been put on the nail
  Stripe ink; bool hasInk = false; float inkDark = 0.f; float inkWet = 0.f;   // dark: 0 violet .. 1 near black
  Stripe paint; bool hasPaint = false; float paintKeep = 1.f; V3 paintCol{0.55f, 0.025f, 0.03f};
};
static inline V3 inkColor(float dark) { return mix(V3{0.20f, 0.025f, 0.34f}, V3{0.012f, 0.008f, 0.010f}, smooth(0.f, 1.f, dark)); }

// shades one point of the finger; false when (x,y) is outside the silhouette
static inline bool shadeFinger(const Finger& f, float x, float y, const Marks& M, const Look& Lk, V3* out, float* edge = nullptr) {
  float q = fq(f, x, y);
  if (edge) *edge = q;
  if (q >= 1.f) return false;
  float nailAmt, foldAmt;
  auto inkAt = [&](float xx, float yy) {
    float c = M.hasInk ? inkCover(M.ink, xx, yy, f.seed) : 0.f;
    return c;
  };
  auto paintAt = [&](float xx, float yy) {
    if (!M.hasPaint) return 0.f;
    float c = inkCover(M.paint, xx, yy, f.seed + 5) * M.paintKeep;
    return c;
  };
  auto H = [&](float xx, float yy) {
    float nA, fA; float h = surfaceH(f, xx, yy, &nA, &fA);
    h += 0.010f * inkAt(xx, yy) * M.inkWet + 0.022f * paintAt(xx, yy);  // wet ink and enamel stand slightly proud
    return h;
  };
  const float e = 0.0045f;
  float h0 = surfaceH(f, x, y, &nailAmt, &foldAmt);
  float hx1 = H(x + e, y), hx0 = H(x - e, y), hy1 = H(x, y + e), hy0 = H(x, y - e);
  V3 n = norm(V3{-(hx1 - hx0) / (2 * e), -(hy1 - hy0) / (2 * e), 1.f});
  // pull the normal towards the silhouette so the finger rounds off instead of ending in a flat wall
  float qq = clampf(q);
  float sx = (x / f.W) * 0.9f * smooth(0.55f, 1.f, qq);
  float syy = (std::max(0.f, y - f.y0) / (f.tipY - f.y0)) * 0.9f * smooth(0.55f, 1.f, qq);
  n = norm(n + V3{sx * 1.1f, syy * 1.1f, -0.15f * smooth(0.6f, 1.f, qq)});

  // albedo
  V3 alb = f.skin;
  float mott = fbm(x * 6 + 3, y * 6 + 1, 3, f.seed + 4);
  alb = alb * (0.88f + 0.24f * mott);
  alb = alb * (1.f - 0.45f * smooth(0.f, 1.f, foldAmt));           // folds around the nail sit darker and redder
  alb = mix(alb, alb * V3{1.15f, 0.78f, 0.72f}, 0.6f * foldAmt);
  float lun = 1.f - smooth(0.f, 1.f, std::sqrt(std::pow(x / 0.34f, 2.f) + std::pow((y + 0.84f) / 0.17f, 2.f)));
  V3 nailAlb = f.nailC * (1.f + 0.34f * lun);
  float freeEdge = smooth(0.17f, 0.34f, y) * nailAmt;               // pale free edge
  nailAlb = mix(nailAlb, V3{0.78f, 0.72f, 0.66f}, 0.55f * freeEdge);
  alb = mix(alb, nailAlb, nailAmt);
  float gloss = 0.05f + 0.60f * nailAmt;

  float ci = inkAt(x, y);
  if (ci > 0.001f) {
    float onNail = nailAmt;
    float k = ci * (0.55f + 0.45f * onNail);                        // the nail takes the stain fully, the skin a little less
    alb = mix(alb, inkColor(M.inkDark), clampf(k * 0.97f));
    gloss = mixf(gloss, 0.85f, ci * M.inkWet);
  }
  float cp = paintAt(x, y);
  if (cp > 0.001f) { alb = mix(alb, M.paintCol, clampf(cp * 0.98f)); gloss = mixf(gloss, 0.95f, cp); }
  gloss = clampf(gloss + 0.35f * Lk.wet);

  // lighting
  V3 L = Lk.L, V{0, 0, 1};
  float ndl = dot(n, L);
  float wrap = clampf((ndl + 0.35f) / 1.35f);
  float sss = std::exp(-std::pow(ndl * 2.3f, 2.f)) * 0.30f * (1 - nailAmt * 0.5f);   // red light leaking through the skin at the terminator
  V3 diff = Lk.keyCol * (Lk.key * wrap) + V3{0.80f, 0.20f, 0.08f} * sss * Lk.key;
  float sky = 0.5f + 0.5f * n.y;
  diff = diff + Lk.fillCol * (Lk.fill * (0.45f + 0.55f * n.z) * (0.7f + 0.3f * sky));
  float ao = 1.f - 0.55f * foldAmt - 0.25f * smooth(0.75f, 1.f, qq);
  V3 col = alb * diff * ao;
  // highlights: window reflection on the glossy nail, tighter spark when the sun is up
  V3 Hh = norm(L + V3{0, 0, 1});
  float ndh = std::max(0.f, dot(n, Hh));
  float spec = std::pow(ndh, mixf(30.f, 260.f, gloss)) * (0.12f + 0.9f * gloss) * Lk.key;
  V3 R = n * (2 * n.z) - V3{0, 0, 1};
  float win = smooth(0.30f, 0.0f, std::sqrt(std::pow(R.x + 0.34f, 2.f) + std::pow((R.y - 0.40f) / 1.6f, 2.f))) * gloss * 0.55f;
  col = col + Lk.keyCol * (spec * 0.6f + win * (0.6f + 0.8f * Lk.sun));
  *out = col;
  return true;
}

// dark out-of-focus background with warm bokeh, the same navy and saffron as the rest of the reel
static inline V3 background(float u, float v, float t) {  // u,v in -0.5..0.5 screen units
  V3 top{0.010f, 0.020f, 0.055f}, bot{0.030f, 0.020f, 0.030f};
  V3 c = mix(bot, top, clampf(v + 0.5f));
  for (int i = 0; i < 14; i++) {
    float px = (hash2(i, 3) - 0.5f) * 1.2f + 0.02f * std::sin(t * 0.5f + i);
    float py = (hash2(i, 9) - 0.5f) * 1.4f + 0.015f * std::cos(t * 0.4f + i * 2);
    float r = 0.05f + 0.07f * hash2(i, 5);
    float d = std::sqrt((u - px) * (u - px) + (v - py) * (v - py));
    float a = (1 - smooth(r * 0.82f, r, d)) * (0.03f + 0.05f * hash2(i, 7));
    V3 bc = (i % 3 == 0) ? V3{1.0f, 0.55f, 0.18f} : (i % 3 == 1 ? V3{0.9f, 0.9f, 1.0f} : V3{0.2f, 0.7f, 0.5f});
    c = c + bc * a;
  }
  return c;
}
