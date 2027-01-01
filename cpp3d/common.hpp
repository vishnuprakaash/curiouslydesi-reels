// Shared pieces for the C++ cutaway shots: vectors, noise, a row-parallel renderer and the RGB24 frame writer.
// Every shot is a standalone program:  shot W H FPS FRAMES [--start N] [--cue name=seconds ...] > frames.rgb
// It writes packed RGB24 frames to stdout and diagnostics to stderr (the same contract as petergpt/cpp-3d-styles, MIT).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

struct V3 { float x, y, z; };
static inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static inline V3 operator*(V3 a, V3 b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 norm(V3 a) { float l = std::sqrt(dot(a, a)); return l > 1e-9f ? a * (1.f / l) : V3{0, 0, 1}; }
static inline V3 mix(V3 a, V3 b, float t) { return a * (1 - t) + b * t; }

static inline float clampf(float x, float a = 0, float b = 1) { return x < a ? a : (x > b ? b : x); }
static inline float mixf(float a, float b, float t) { return a + (b - a) * t; }
static inline float smooth(float a, float b, float x) {
  float t = clampf((x - a) / (b - a)); return t * t * (3 - 2 * t);
}
static inline float ease(float t) { t = clampf(t); return t * t * (3 - 2 * t); }

// ---- value noise -----------------------------------------------------------------------------------------------
static inline float hash2(int x, int y, int s = 0) {
  uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)s * 2246822519u;
  h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16;
  return (h & 0xffffff) / 16777215.f;
}
static inline float vnoise(float x, float y, int s = 0) {
  int xi = (int)std::floor(x), yi = (int)std::floor(y);
  float fx = x - xi, fy = y - yi; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
  float a = hash2(xi, yi, s), b = hash2(xi + 1, yi, s), c = hash2(xi, yi + 1, s), d = hash2(xi + 1, yi + 1, s);
  return mixf(mixf(a, b, fx), mixf(c, d, fx), fy);
}
static inline float fbm(float x, float y, int oct = 3, int s = 0) {
  float v = 0, a = 0.5f;
  for (int i = 0; i < oct; i++) { v += a * vnoise(x, y, s + i); x *= 2.03f; y *= 2.03f; a *= 0.5f; }
  return v;
}

// ---- frame buffer ----------------------------------------------------------------------------------------------
struct Img {
  int w = 0, h = 0; std::vector<V3> px;
  Img(int W, int H) : w(W), h(H), px((size_t)W * H, V3{0, 0, 0}) {}
  V3& at(int x, int y) { return px[(size_t)y * w + x]; }
  V3 sample(float x, float y) {  // bilinear, clamped
    x = clampf(x, 0, w - 1.001f); y = clampf(y, 0, h - 1.001f);
    int xi = (int)x, yi = (int)y; float fx = x - xi, fy = y - yi;
    V3 a = mix(at(xi, yi), at(xi + 1, yi), fx), b = mix(at(xi, yi + 1), at(xi + 1, yi + 1), fx);
    return mix(a, b, fy);
  }
};

static inline void parallel_rows(int H, const std::function<void(int)>& fn) {
  int n = (int)std::max(1u, std::thread::hardware_concurrency());
  std::vector<std::thread> th;
  for (int t = 0; t < n; t++) th.emplace_back([&, t] { for (int y = t; y < H; y += n) fn(y); });
  for (auto& x : th) x.join();
}

// ACES-ish filmic curve, then sRGB, plus a little grain so flat gradients do not band after H.264.
static inline void write_frame(Img& im, int frame, FILE* out = stdout) {
  std::vector<uint8_t> buf((size_t)im.w * im.h * 3);
  for (int y = 0; y < im.h; y++) for (int x = 0; x < im.w; x++) {
    V3 c = im.at(x, y); float g = (hash2(x, y, frame + 77) - 0.5f) * (1.6f / 255.f);
    float ch[3] = {c.x, c.y, c.z};
    for (int k = 0; k < 3; k++) {
      float v = ch[k]; v = (v * (2.51f * v + 0.03f)) / (v * (2.43f * v + 0.59f) + 0.14f);
      v = clampf(v); v = v <= 0.0031308f ? 12.92f * v : 1.055f * std::pow(v, 1 / 2.4f) - 0.055f;
      buf[((size_t)y * im.w + x) * 3 + k] = (uint8_t)std::lround(clampf(v + g) * 255.f);
    }
  }
  fwrite(buf.data(), 1, buf.size(), out);
}

// ---- command line ----------------------------------------------------------------------------------------------
struct Args {
  int W = 720, H = 1280, FPS = 30, N = 90, start = 0; std::map<std::string, float> cue;
  float cuef(const char* k, float d) const { auto it = cue.find(k); return it == cue.end() ? d : it->second; }
};
static inline Args parse(int argc, char** argv) {
  Args a; if (argc >= 5) { a.W = atoi(argv[1]); a.H = atoi(argv[2]); a.FPS = atoi(argv[3]); a.N = atoi(argv[4]); }
  for (int i = 5; i < argc; i++) {
    std::string s = argv[i];
    if (s == "--start" && i + 1 < argc) a.start = atoi(argv[++i]);
    else if (s == "--cue" && i + 1 < argc) { std::string kv = argv[++i]; auto p = kv.find('='); if (p != std::string::npos) a.cue[kv.substr(0, p)] = (float)atof(kv.c_str() + p + 1); }
  }
  return a;
}
