// Cutaway for "On your nail, it reacts, and light turns the mark dark."
// A fingertip in macro: a brush paints the violet election-ink stripe from the free edge of the nail down to the cuticle (how
// voters are marked), the ink stays wet and violet for a moment, then window light turns into low sun and the stripe darkens to
// near black. Cues (seconds from the start of the shot): brush (brush touches), react (colour starts to turn), light (sun comes up).
#include "macro.hpp"

int main(int argc, char** argv) {
  Args A = parse(argc, argv);
  const float tBrush = A.cuef("brush", 0.10f), tReact = A.cuef("react", 1.0f), tLight = A.cuef("light", 1.6f);
  const float brushDur = std::max(0.5f, A.cuef("brush_dur", 0.85f));
  Finger F;
  Img im(A.W, A.H);
  for (int fr = 0; fr < A.N; fr++) {
    float t = (A.start + fr) / (float)A.FPS;
    // camera: slow push-in and drift, finger tilted a little so it is not a diagram
    float prog = clampf(t / 6.f);
    float viewW = mixf(2.55f, 2.15f, ease(prog)), viewH = viewW * A.H / A.W;
    float cx = mixf(0.05f, -0.03f, prog), cy = mixf(-0.30f, -0.52f, ease(prog));
    float ang = (mixf(-9.f, -5.f, prog)) * 3.14159265f / 180.f, ca = std::cos(ang), sa = std::sin(ang);

    Marks M; M.hasInk = true;
    M.ink.grow = ease((t - tBrush) / brushDur);
    float done = smooth(tBrush + brushDur, tBrush + brushDur + 1.2f, t);
    M.ink.spread = done;
    M.inkWet = 1.f - 0.75f * smooth(tBrush + brushDur, tReact + 0.5f, t);
    M.inkDark = 0.28f * smooth(tReact, tLight, t) + 0.72f * smooth(tLight + 0.05f, tLight + 1.1f, t);
    Look Lk; Lk.sun = smooth(tLight - 0.1f, tLight + 0.7f, t);
    Lk.L = norm(mix(V3{-0.55f, 0.50f, 0.66f}, V3{-0.78f, 0.20f, 0.48f}, Lk.sun));
    Lk.keyCol = mix(V3{1.0f, 0.93f, 0.82f}, V3{1.0f, 0.78f, 0.50f}, Lk.sun);
    Lk.key = mixf(1.5f, 2.6f, Lk.sun);

    Brush B;
    {
      float tt = t - tBrush;
      float bx = 0.01f * std::sin(M.ink.yTip() * 9.f);
      float by = M.ink.yTip();
      float lift = smooth(tBrush + brushDur - 0.05f, tBrush + brushDur + 0.9f, t);   // brush rises away when the stripe is done
      float arrive = smooth(-0.55f, 0.f, tt);                                    // and comes in from outside the frame
      float z0 = surfaceH(F, bx, by) + 0.012f;
      B.on = t > tBrush - 0.6f && lift < 0.999f;
      float h = (1 - arrive) * 0.9f;
      B.tip = {bx + (1 - arrive) * 0.9f + lift * 0.9f, by + (1 - arrive) * 0.7f + lift * 0.6f, z0 + h + lift * 1.1f};
      B.dir = norm(V3{0.46f, 0.30f, 0.84f});
    }
    const float sc = viewW / A.W;
    parallel_rows(A.H, [&](int py) {
      for (int px = 0; px < A.W; px++) {
        V3 acc{0, 0, 0};
        for (int sy = 0; sy < 2; sy++) for (int sx = 0; sx < 2; sx++) {
          float u = ((px + 0.25f + 0.5f * sx) / A.W - 0.5f), v = -((py + 0.25f + 0.5f * sy) / A.H - 0.5f);
          float wx = u * viewW, wy = v * viewH;
          float x = cx + wx * ca - wy * sa, y = cy + wx * sa + wy * ca;
          V3 c; float q;
          if (!shadeFinger(F, x, y, M, Lk, &c, &q)) {
            c = background(u, v, t);
            c = c * (1.f - 0.60f * std::exp(-(q - 1.f) * 5.f));   // contact shadow where the finger meets the dark table
          }
          if (B.on) {
            float sh = 0;
            float bh = B.hAt(x, y, &sh);
            float fh = surfaceH(F, x, y);
            if (q >= 1.f) fh = 0.f;
            if (bh > fh) {
              V3 bc = brushColor(sh);
              float e = 0.01f;
              float gx = (B.hAt(x + e, y) - B.hAt(x - e, y)), gy = (B.hAt(x, y + e) - B.hAt(x, y - e));
              if (gx < -1e8f || gx > 1e8f || gy < -1e8f || gy > 1e8f) { gx = 0; gy = 0; }
              V3 n = norm(V3{-gx / (2 * e), -gy / (2 * e), 1.f});
              float nd = clampf(dot(n, Lk.L)) * Lk.key + 0.25f;
              float sp = std::pow(std::max(0.f, dot(n, norm(Lk.L + V3{0, 0, 1}))), sh > 0.62f && sh < 1.15f ? 60.f : 24.f);
              c = bc * nd + V3{1, 0.95f, 0.9f} * sp * (sh > 0.62f ? 0.9f : 0.15f);
            } else if (q < 1.f) {
              // the brush shades the skin and the wet ink under it
              float rh = fh; bool shadow = false;
              for (int k = 1; k <= 28 && !shadow; k++) {
                float s = 0.03f * k;
                float bh2 = B.hAt(x + Lk.L.x * s / Lk.L.z, y + Lk.L.y * s / Lk.L.z);
                if (bh2 > rh + Lk.L.z * 0 + s) shadow = true;
              }
              if (shadow) c = c * 0.55f;
            }
          }
          acc = acc + c;
        }
        // light bloom from the sun cue: lifts the whole picture a touch
        V3 outc = acc * 0.25f;
        im.at(px, py) = outc * (1.f + 0.10f * Lk.sun);
      }
    });
    // vignette
    for (int py = 0; py < A.H; py++) for (int px = 0; px < A.W; px++) {
      float u = px / (float)A.W - 0.5f, v = py / (float)A.H - 0.5f;
      im.at(px, py) = im.at(px, py) * (1.f - 0.55f * smooth(0.25f, 0.85f, std::sqrt(u * u * 1.3f + v * v * 0.6f)));
    }
    write_frame(im, A.start + fr);
    if (fr == 0) fprintf(stderr, "nail_ink %dx%d fps %d frames %d\n", A.W, A.H, A.FPS, A.N);
  }
  return 0;
}
