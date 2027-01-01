import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col, easeOut } from "../theme";
import { RoleFigure, ROLE_NAMES } from "./Roles";

// A side-view, cut-away illustrated landscape that the daily script builds from JSON: ground profile,
// sea/lake/river/canal, rice or wheat fields, mud walls, pumps moving water, sluice gates, palms,
// houses, boats, mountains, dimension markers and flow arrows; for geology: rock cross-sections
// (`soil: "rock"`), tectonic plates (`slab`), rising magma (`magma`) and an erupting vent (`plume`). Each element can appear on a spoken
// word ("at"), so the scene builds up as the voice explains it.
//
// Coordinates: x 0-100 across the screen, y 0-100 "elevation" inside the picture band
// (0 = bottom of the band, 100 = top). The band sits between the headline and the captions.

const X0 = 0, X1 = 1080, YTOP = 610, YBOT = 1180;
const px = (x: number) => X0 + (X1 - X0) * x / 100;
let LO = 0, HI = 100;  // elevation range shown, fitted to the scene so the picture fills the band
const py = (y: number) => YBOT - (YBOT - YTOP) * (y - LO) / (HI - LO);
const sh = (h: number) => (YBOT - YTOP) * h / (HI - LO);
const rnd = (i: number) => { const v = Math.sin(i * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

type El = { type: string; at?: string; label?: string; color?: string; [k: string]: any };
export type DioramaProps = { sky?: string; sun?: boolean; rain?: boolean; clouds?: number; ground?: number[][]; elements?: El[]; zoom?: number; soil?: string };

const groundY = (g: number[][], x: number) => {
  if (!g.length) return 30;
  if (x <= g[0][0]) return g[0][1];
  for (let i = 1; i < g.length; i++) if (x <= g[i][0]) {
    const [xa, ya] = g[i - 1], [xb, yb] = g[i];
    return ya + (yb - ya) * (x - xa) / Math.max(0.001, xb - xa);
  }
  return g[g.length - 1][1];
};

const Label = ({ x, y, text, color, o, size = 36, anchor = "middle" }: { x: number; y: number; text: string; color: string; o: number; size?: number; anchor?: string }) => {
  if (!text || o <= 0.01) return null;
  const w = text.length * size * 0.62 + 34;
  const bx = anchor === "middle" ? x - w / 2 : anchor === "start" ? x - 17 : x - w + 17;
  const cx = Math.min(Math.max(bx, 20), 1060 - w);
  return (
    <g opacity={o} transform={`translate(0 ${(1 - o) * 14})`}>
      <rect x={cx} y={y - size * 0.95} width={w} height={size * 1.35} rx={size * 0.4} fill="rgba(5,10,24,0.72)" stroke={color} strokeWidth={3} />
      <text x={cx + w / 2} y={y} textAnchor="middle" fontFamily={XBOLD} fontSize={size} fill={color}>{text.toUpperCase()}</text>
    </g>
  );
};

const RicePlant = ({ x, y, s, sway, dark, crop }: { x: number; y: number; s: number; sway: number; dark?: boolean; crop?: string }) => {
  if (s <= 0.01) return null;
  const g = crop === "ripe" ? (dark ? "#b8952f" : "#e2c25a") : dark ? "#3f9a3a" : "#6fd35a", h = (crop === "wheat" ? 58 : 50) * s;
  const blades = [-0.5, -0.2, 0.15, 0.45];
  return (
    <g>
      {blades.map((b, i) => (
        <path key={i} d={`M ${x} ${y} Q ${x + b * 18 + sway * 0.5} ${y - h * 0.6} ${x + b * 34 + sway} ${y - h * (0.8 + 0.25 * Math.abs(b))}`}
          stroke={g} strokeWidth={4.5} fill="none" strokeLinecap="round" />
      ))}
      {crop === "wheat" && <ellipse cx={x + sway} cy={y - h - 6} rx={6} ry={13} fill="#e7c25a" />}
      {crop !== "wheat" && s > 0.7 && <path d={`M ${x + 4} ${y - h * 0.9} q ${12 + sway} -8 ${18 + sway} ${4}`} stroke="#d9c76a" strokeWidth={4} fill="none" strokeLinecap="round" />}
    </g>
  );
};

const Palm = ({ x, y, s, t, i }: { x: number; y: number; s: number; t: number; i: number }) => {
  const h = 210 * s, sw = Math.sin(t * 1.6 + i) * 6;
  const top = { x: x + 26 + sw, y: y - h };
  return (
    <g>
      <path d={`M ${x} ${y} Q ${x + 30} ${y - h * 0.5} ${top.x} ${top.y}`} stroke="#8a5a2b" strokeWidth={14 * s} fill="none" strokeLinecap="round" />
      {[-150, -110, -60, -20, 25, 70].map((a, k) => {
        const r = (a + sw * 2) * Math.PI / 180, L = 95 * s;
        const ex = top.x + Math.cos(r) * L, ey = top.y + Math.sin(r) * L * 0.55 + 20 * s;
        return <path key={k} d={`M ${top.x} ${top.y} Q ${(top.x + ex) / 2} ${top.y - 30 * s} ${ex} ${ey}`} stroke="#2f9e4b" strokeWidth={13 * s} fill="none" strokeLinecap="round" />;
      })}
      <circle cx={top.x - 4} cy={top.y + 8} r={9 * s} fill="#6b4a1f" /><circle cx={top.x + 9} cy={top.y + 10} r={9 * s} fill="#6b4a1f" />
    </g>
  );
};

export const Diorama = (p: DioramaProps & { at: (w?: string, fallback?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const g = p.ground && p.ground.length ? p.ground : [[0, 30], [100, 30]];
  const els = p.elements || [];
  {
    const ys = g.map((q) => q[1]);
    els.forEach((e) => {
      if (typeof e.level === "number") ys.push(e.level); if (e.type === "water" && typeof e.to === "number") ys.push(e.to); if (typeof e.y === "number") ys.push(e.y);
      if (e.type === "wall") ys.push(groundY(g, e.x ?? 50) + (e.height ?? 20));
      if (e.type === "mountain") ys.push(groundY(g, e.x ?? 50) + (e.height ?? 60));
      if (e.type === "hedge") ys.push(groundY(g, ((e.x0 ?? 30) + (e.x1 ?? 70)) / 2) + (e.height ?? 14));
      if (e.top != null) ys.push(e.top);
      [e.from, e.to].forEach((q: any) => { if (e.type !== "arrow" && Array.isArray(q)) ys.push(q[1]); });
      (e.points || []).forEach((q: number[]) => ys.push(q[1]));
    });
    const lo = Math.min(...ys), hi = Math.max(...ys);  // ys includes the ground, plates and magma, so nothing falls below the cut-away
    LO = lo - Math.max(6, (hi - lo) * 0.3); HI = hi + Math.max(12, (hi - lo) * 0.6);
  }
  const tOn = (e: El, k: number) => p.at(e.at, 0.25 + k * 0.22);
  const pop = (t0: number) => spring({ frame: f - t0 * fps, fps, config: { damping: 15, stiffness: 140 } });
  const grow = (t0: number, d = 1.0) => easeOut((t - t0) / d);
  // camera: frame {x, y, zoom} (diorama units) -> optional to {x, y, zoom} moving from to_at for to_s seconds
  const BC = (YTOP - 140 + YBOT + 50) / 2;
  const fr: any = (p as any).frame || null;
  const cam = (() => {
    const base = { cx: 540, cy: BC, z: 1 + (p.zoom ?? 0.06) * easeOut(t / 6) };
    if (!fr) return base;
    const a = { cx: px(fr.x ?? 50), cy: fr.y != null ? py(fr.y) : BC, z: Math.max(1, fr.zoom ?? 1.6) };
    if (!fr.to) return { ...a, z: a.z * (1 + 0.04 * easeOut(t / 6)) };
    const b = { cx: px(fr.to.x ?? fr.x ?? 50), cy: fr.to.y != null ? py(fr.to.y) : a.cy, z: Math.max(1, fr.to.zoom ?? a.z) };
    const t0 = p.at(fr.to_at, 0.4), u = easeOut(clamp((t - t0) / (fr.to_s ?? 2.4)));
    const sm = u * u * (3 - 2 * u);
    return { cx: a.cx + (b.cx - a.cx) * sm, cy: a.cy + (b.cy - a.cy) * sm, z: a.z + (b.z - a.z) * sm };
  })();
  const camT = `translate(540 ${BC}) scale(${cam.z}) translate(${-cam.cx} ${-cam.cy})`;
  const toScreen = (x: number, y: number) => ({ x: 540 + cam.z * (x - cam.cx), y: BC + cam.z * (y - cam.cy) });
  const sky = p.sky || "day";
  const skyCols = sky === "night" ? ["#0b1430", "#1b2a55"] : sky === "dusk" ? ["#2a2f6b", "#f08a4b"] : ["#5fb0ff", "#cfeaff"];
  const gpts = g.map(([x, y]) => `${px(x)},${py(y)}`).join(" ");
  const groundPath = `M ${px(-2)} ${py(g[0][1])} L ${gpts} L ${px(102)} ${py(g[g.length - 1][1])} L ${px(102)} ${YBOT + 40} L ${px(-2)} ${YBOT + 40} Z`;
  const labels: React.ReactElement<any>[] = [];
  const placeLabels = () => {
    const boxes: number[][] = [];
    return labels.map((el) => {
      const pr: any = el.props; const size = pr.size ?? 36, w = String(pr.text).length * size * 0.62 + 34, h = size * 1.35;
      const sp = toScreen(pr.x, pr.y);
      let y = Math.min(Math.max(sp.y, YTOP - 80), YBOT + 20); const px0 = Math.min(Math.max(sp.x, 60), 1020);
      const x0 = pr.anchor === "start" ? px0 - 17 : pr.anchor === "end" ? px0 - w + 17 : px0 - w / 2;
      for (let k = 0; k < 8 && boxes.some((b) => x0 < b[2] + 10 && x0 + w > b[0] - 10 && y - h < b[3] + 6 && y > b[1] - 6); k++) y -= h + 8;
      boxes.push([x0, y - h, x0 + w, y]);
      return React.cloneElement(el, { y, x: px0 });
    });
  };

  const waters = els.map((e, k) => ({ e, k })).filter(({ e }) => e.type === "water");
  const wide = waters.slice().sort((a, b) => ((b.e.x1 ?? 0) - (b.e.x0 ?? 0)) - ((a.e.x1 ?? 0) - (a.e.x0 ?? 0)))[0];   // fish, algae, bubbles live in the biggest water
  const levelOf = (e: El, k: number) => {
    if (e.to == null) return e.level ?? 40;
    const t0 = p.at(e.to_at ?? e.at, 1.2);
    return interpolate(t, [t0, t0 + (e.to_s ?? 2.2)], [e.level ?? 40, e.to], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  };

  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="dsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={skyCols[0]} /><stop offset="1" stopColor={skyCols[1]} /></linearGradient>
        <linearGradient id="dsoil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8b5a32" /><stop offset="0.5" stopColor="#6b4426" /><stop offset="1" stopColor="#3f2716" /></linearGradient>
        <linearGradient id="dsea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3fa6e8" /><stop offset="1" stopColor="#0f3f86" /></linearGradient>
        <linearGradient id="dlake" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#4fc3d9" /><stop offset="1" stopColor="#14607a" /></linearGradient>
        <linearGradient id="drock" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#5a4a44" /><stop offset="0.55" stopColor="#3b302d" /><stop offset="1" stopColor="#1f1918" /></linearGradient>
        <linearGradient id="dlava" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#ff3d1f" /><stop offset="0.6" stopColor="#ff8a1f" /><stop offset="1" stopColor="#ffd36a" /></linearGradient>
        <linearGradient id="dsalt" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="rgba(240,84,70,0.0)" /><stop offset="1" stopColor="rgba(240,84,70,0.65)" /></linearGradient>
        <clipPath id="dband"><rect x={0} y={YTOP - 140} width={1080} height={YBOT - YTOP + 190} rx={36} /></clipPath>
      </defs>
      <g>
        <g clipPath="url(#dband)"><g transform={camT}>
          <rect x={0} y={YTOP - 140} width={1080} height={YBOT - YTOP + 190} fill="url(#dsky)" />
          {p.sun !== false && sky !== "night" && <circle cx={860} cy={YTOP - 30} r={58} fill="#ffe08a" opacity={0.95} style={{ filter: "drop-shadow(0 0 30px #ffd36a)" }} />}
          {Array.from({ length: p.clouds ?? 2 }).map((_, i) => {
            const cx = ((rnd(i) * 1080 + t * (12 + 8 * rnd(i + 3))) % 1300) - 110, cy = YTOP - 90 + rnd(i + 7) * 90;
            return <g key={i} opacity={0.9} fill={p.rain ? "#9aa6b8" : "#ffffff"}><ellipse cx={cx} cy={cy} rx={80} ry={30} /><ellipse cx={cx + 50} cy={cy - 18} rx={55} ry={28} /><ellipse cx={cx - 45} cy={cy - 8} rx={45} ry={22} /></g>;
          })}
          {p.rain && Array.from({ length: 60 }).map((_, i) => {
            const x = rnd(i) * 1080, ph = (t * 1.6 + rnd(i + 2)) % 1, y = YTOP - 60 + ph * (YBOT - YTOP);
            return <line key={i} x1={x} y1={y} x2={x - 8} y2={y + 26} stroke="rgba(220,235,255,0.7)" strokeWidth={3} />;
          })}
          {/* far mountains */}
          {els.map((e, k) => e.type !== "mountain" ? null : (() => {
            const s = grow(tOn(e, k), 1.2), x = px(e.x ?? 50), h = sh(e.height ?? 60) * s, w = (e.width ?? 30) * 10.8;
            const base = py(groundY(g, e.x ?? 50));
            return <g key={k}>
              <polygon points={`${x - w / 2},${base} ${x},${base - h} ${x + w / 2},${base}`} fill="#5d6f8f" />
              {e.snow && <polygon points={`${x - w * 0.12},${base - h * 0.76} ${x},${base - h} ${x + w * 0.12},${base - h * 0.76}`} fill="#f4f8ff" />}
            </g>;
          })())}
          {/* water bodies (behind the ground) */}
          {waters.map(({ e, k }) => {
            const o = grow(tOn(e, k), 0.6), lv = levelOf(e, k), y = py(lv), x0 = px(e.x0 ?? 0), x1 = px(e.x1 ?? 100);
            let d = `M ${x0} ${y}`;
            for (let x = x0; x <= x1; x += 18) d += ` L ${x} ${y + Math.sin(x / 40 + t * 2.2 + k) * 4}`;
            d += ` L ${x1} ${YBOT + 40} L ${x0} ${YBOT + 40} Z`;
            const fill = e.kind === "lake" || e.kind === "canal" || e.kind === "river" ? "url(#dlake)" : "url(#dsea)";
            if (e.label) labels.push(<Label key={`wl${k}`} x={(x0 + x1) / 2} y={y + 70} text={e.label} color={col(e.color, C.sky)} o={o} />);
            return <g key={k} opacity={o}>
              <path d={d} fill={fill} />
              {e.salt && <rect x={x0} y={y} width={x1 - x0} height={YBOT - y} fill="url(#dsalt)" opacity={grow(p.at(e.salt_at, 1.5), 1.2)} />}
            </g>;
          })}
          {/* ground cut-away */}
          <path d={groundPath} fill={p.soil === "rock" ? "url(#drock)" : "url(#dsoil)"} />
          {[0.35, 0.62].map((d, i) => <path key={i} d={`M ${px(-2)} ${py(g[0][1]) + (YBOT - py(g[0][1])) * d} ${g.map(([x, y]) => `L ${px(x)} ${py(y) + (YBOT - py(y)) * d}`).join(" ")} L ${px(102)} ${py(g[g.length - 1][1]) + (YBOT - py(g[g.length - 1][1])) * d}`}
            stroke="rgba(0,0,0,0.18)" strokeWidth={6} fill="none" strokeDasharray="22 14" />)}
          <polyline points={`${px(-2)},${py(g[0][1])} ${gpts} ${px(102)},${py(g[g.length - 1][1])}`} fill="none" stroke={p.soil === "rock" ? "#7d6a5f" : "#4caf50"} strokeWidth={8} strokeLinejoin="round" />
          {/* foreground elements */}
          {els.map((e, k) => {
            const t0 = tOn(e, k), o = grow(t0, 0.5), c = col(e.color, C.gold);
            const gx = (x: number) => py(groundY(g, x));
            switch (e.type) {
              case "field": {
                const x0 = e.x0 ?? 20, x1 = e.x1 ?? 80, n = Math.max(3, Math.round((x1 - x0) / 2.6));
                if (e.label) labels.push(<Label key={`fl${k}`} x={px((x0 + x1) / 2)} y={gx((x0 + x1) / 2) - 120} text={e.label} color={col(e.color, C.leaf)} o={o} />);
                return <g key={k}>
                  {e.flooded && <rect x={px(x0)} y={gx((x0 + x1) / 2) - 8} width={px(x1) - px(x0)} height={10} fill="rgba(120,200,255,0.55)" opacity={o} />}
                  {Array.from({ length: n }).map((_, i) => {
                    const x = x0 + (x1 - x0) * (i + 0.5) / n, s = grow(t0 + i * 0.03, 0.8), sw = Math.sin(t * 2 + i * 0.6) * 5;
                    return <g key={i}><RicePlant x={px(x) + 8} y={gx(x) - 4} s={s * 0.85} sway={sw} dark crop={e.crop} /><RicePlant x={px(x)} y={gx(x) + 2} s={s} sway={sw} crop={e.crop} /></g>;
                  })}
                </g>;
              }
              case "wall": {
                const x = e.x ?? 50, w = (e.width ?? 5) * 10.8, base = gx(x), hh = sh(e.height ?? 20) * grow(t0, 1.0);
                const fill = e.kind === "stone" ? "#9aa0a8" : e.kind === "concrete" ? "#b9c0c9" : "#7a4a24";
                if (e.label) labels.push(<Label key={`wa${k}`} x={px(x)} y={base - hh - 40} text={e.label} color={c} o={o} />);
                return <g key={k}>
                  <path d={`M ${px(x) - w} ${base + 4} L ${px(x) - w * 0.32} ${base - hh} L ${px(x) + w * 0.32} ${base - hh} L ${px(x) + w} ${base + 4} Z`} fill={fill} stroke="rgba(0,0,0,0.35)" strokeWidth={3} />
                  {e.kind !== "concrete" && hh > 10 && <path d={`M ${px(x) - w * 0.32} ${base - hh} L ${px(x) + w * 0.32} ${base - hh}`} stroke="#4caf50" strokeWidth={7} />}
                </g>;
              }
              case "gate": {
                const x = e.x ?? 50, w = (e.width ?? 4) * 10.8, top = py(e.top ?? 70), bot = gx(x), d = grow(t0, 1.2);
                const gy = top + (bot - top) * d * 0.98;
                if (e.label) labels.push(<Label key={`ga${k}`} x={px(x)} y={top - 50} text={e.label} color={c} o={grow(t0 - 0.6, 0.4) || 1} />);
                return <g key={k}>
                  <rect x={px(x) - w / 2 - 14} y={top - 20} width={14} height={bot - top + 24} fill="#5b6475" />
                  <rect x={px(x) + w / 2} y={top - 20} width={14} height={bot - top + 24} fill="#5b6475" />
                  <rect x={px(x) - w / 2} y={top - 20} width={w} height={14} fill="#5b6475" />
                  <rect x={px(x) - w / 2} y={gy - (bot - top) * 0.6} width={w} height={(bot - top) * 0.6} fill="#c9d3e0" stroke="#5b6475" strokeWidth={4} />
                </g>;
              }
              case "pump": {
                const x = e.x ?? 40, tx = e.to_x ?? x + 25, y0 = gx(x) - 6;
                const peak = Math.max(groundY(g, x), groundY(g, (x + tx) / 2), groundY(g, tx)) + (e.lift ?? 14);
                const ty = e.to_y != null ? py(e.to_y) : gx(tx) - 4;
                const cx = px((x + tx) / 2), cy = py(peak);
                const pt = (u: number) => ({ x: (1 - u) ** 2 * px(x) + 2 * (1 - u) * u * cx + u * u * px(tx), y: (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u * u * ty });
                if (e.label) labels.push(<Label key={`pu${k}`} x={px(x)} y={y0 - 120} text={e.label} color={col(e.color, C.teal)} o={o} />);
                return <g key={k} opacity={o}>
                  <path d={`M ${px(x)} ${y0} Q ${cx} ${cy} ${px(tx)} ${ty}`} stroke="#6b7a90" strokeWidth={16} fill="none" strokeLinecap="round" />
                  {Array.from({ length: 10 }).map((_, i) => { const u = ((t - t0) * 0.6 + i / 10) % 1, q = pt(u); return t > t0 ? <circle key={i} cx={q.x} cy={q.y} r={7} fill="#8fd8ff" /> : null; })}
                  {t > t0 && [0, 1, 2].map((i) => { const ph = ((t - t0) * 1.4 + i / 3) % 1; return <circle key={`s${i}`} cx={px(tx) + 10 * ph} cy={ty + 30 * ph * ph} r={8 * (1 - ph) + 2} fill="#8fd8ff" opacity={1 - ph} />; })}
                  <rect x={px(x) - 60} y={y0 - 84} width={120} height={86} rx={12} fill="#3d4a5f" stroke="#c9d3e0" strokeWidth={3} />
                  <g transform={`rotate(${(t - t0) * 240} ${px(x)} ${y0 - 41})`}>
                    {[0, 60, 120].map((a) => <line key={a} x1={px(x) - 30} y1={y0 - 41} x2={px(x) + 30} y2={y0 - 41} stroke="#ffd36a" strokeWidth={5} transform={`rotate(${a} ${px(x)} ${y0 - 41})`} />)}
                  </g>
                </g>;
              }
              case "wheel": {  // hand/foot-turned water wheel lifting water over a wall, with a person working it
                const x = e.x ?? 45, base = gx(x), R = 62 * (e.size ?? 1), cxw = px(x), cyw = base - R * 0.55;
                const spin = t > t0 ? (t - t0) * 140 : 0, dir = (e.to_x ?? x - 10) < x ? -1 : 1;
                if (e.label) labels.push(<Label key={`wh${k}`} x={cxw} y={cyw - R - 110} text={e.label} color={col(e.color, C.gold)} o={o} />);
                const leg = Math.sin((t - t0) * 7) * 12;
                return <g key={k} opacity={o}>
                  <g transform={`rotate(${spin * dir} ${cxw} ${cyw})`}>
                    <circle cx={cxw} cy={cyw} r={R} fill="none" stroke="#8a5a2b" strokeWidth={8} />
                    {Array.from({ length: 8 }).map((_, i) => { const a = i * Math.PI / 4; return <g key={i}>
                      <line x1={cxw} y1={cyw} x2={cxw + Math.cos(a) * R} y2={cyw + Math.sin(a) * R} stroke="#8a5a2b" strokeWidth={6} />
                      <rect x={cxw + Math.cos(a) * R - 9} y={cyw + Math.sin(a) * R - 9} width={18} height={18} fill="#6b4426" /></g>; })}
                  </g>
                  <circle cx={cxw} cy={cyw} r={9} fill="#3f2716" />
                  {t > t0 && [0, 1, 2].map((i) => { const ph = ((t - t0) * 1.3 + i / 3) % 1; return <circle key={i} cx={cxw + dir * (R + ph * 40)} cy={cyw - R * 0.4 + ph * ph * 50} r={8 * (1 - ph) + 2} fill="#8fd8ff" opacity={1 - ph} />; })}
                  {/* the worker on a frame above the wheel */}
                  <line x1={cxw - 40} y1={cyw - R - 34} x2={cxw + 40} y2={cyw - R - 34} stroke="#6b4426" strokeWidth={7} />
                  <g stroke="#3a2a1f" strokeWidth={7} strokeLinecap="round" fill="none">
                    <line x1={cxw} y1={cyw - R - 34} x2={cxw} y2={cyw - R - 92} />
                    <line x1={cxw} y1={cyw - R - 62} x2={cxw - 26} y2={cyw - R - 40} />
                    <line x1={cxw} y1={cyw - R - 92} x2={cxw - 14 + leg} y2={cyw - R + 2} />
                    <line x1={cxw} y1={cyw - R - 92} x2={cxw + 14 - leg} y2={cyw - R + 2} />
                  </g>
                  <circle cx={cxw} cy={cyw - R - 108} r={16} fill="#8a5a3c" />
                  <path d={`M ${cxw - 20} ${cyw - R - 116} Q ${cxw} ${cyw - R - 132} ${cxw + 20} ${cyw - R - 116}`} fill="#f2efe8" />
                </g>;
              }
              case "palm": return <g key={k} opacity={o}><Palm x={px(e.x ?? 50)} y={gx(e.x ?? 50)} s={(e.size ?? 1) * (0.6 + 0.4 * o)} t={t} i={k} /></g>;
              case "house": {
                const x = px(e.x ?? 50), y = gx(e.x ?? 50), s = (e.size ?? 1) * (0.7 + 0.3 * o);
                return <g key={k} opacity={o} transform={`translate(${x} ${y}) scale(${s})`}>
                  <rect x={-50} y={-70} width={100} height={70} fill="#f2e3c6" stroke="#6b4426" strokeWidth={3} />
                  <polygon points="-64,-68 0,-120 64,-68" fill="#c0573a" /><rect x={-14} y={-40} width={28} height={40} fill="#6b4426" />
                </g>;
              }
              case "boat": {
                const w = waters[0]?.e; const lv = waters.length ? levelOf(w, waters[0].k) : 40;
                const xa = e.x0 ?? 5, xb = e.x1 ?? 30, u = ((t - t0) / Math.max(2, e.secs ?? 8)) % 1;
                const x = px(xa + (xb - xa) * (e.loop === false ? clamp(u) : u)), y = py(e.level ?? lv) + Math.sin(t * 2.4) * 4;
                return <g key={k} opacity={o} transform={`translate(${x} ${y})`}>
                  <path d="M -70 -6 Q 0 34 70 -6 Z" fill="#7a4a24" stroke="#3f2716" strokeWidth={3} />
                  <path d="M -40 -8 Q 0 -44 40 -8 Z" fill="#e8c98a" stroke="#6b4426" strokeWidth={3} />
                </g>;
              }
              case "level": {
                const y = py(e.y ?? 50), d = grow(t0, 0.8);
                labels.push(<Label key={`lv${k}`} x={e.label_x != null ? px(e.label_x) : 870} y={y - 18} text={e.label || "SEA LEVEL"} color={col(e.color, C.white)} o={o} size={32} />);
                return <line key={k} x1={0} y1={y} x2={1080 * d} y2={y} stroke={col(e.color, C.white)} strokeWidth={5} strokeDasharray="26 16" opacity={0.95} />;
              }
              case "measure": {
                const x = px(e.x ?? 50), ya = py(e.y0 ?? 30), yb = py(e.y1 ?? 50), d = grow(t0, 0.7), ym = ya + (yb - ya) * d;
                if (d > 0.05) labels.push(<Label key={`me${k}`} x={x + 30} y={(ya + yb) / 2 + 12} text={e.label || ""} color={c} o={o} size={46} anchor="start" />);
                return <g key={k} opacity={o} stroke={c} strokeWidth={6}>
                  <line x1={x} y1={ya} x2={x} y2={ym} /><line x1={x - 22} y1={ya} x2={x + 22} y2={ya} />{d > 0.98 && <line x1={x - 22} y1={yb} x2={x + 22} y2={yb} />}
                </g>;
              }
              case "arrow": {
                const [ax, ay] = e.from || [20, 50], [bx, by] = e.to || [80, 50], d = grow(t0, 0.9);
                const x2 = px(ax + (bx - ax) * d), y2 = py(ay + (by - ay) * d), ang = Math.atan2(y2 - py(ay), x2 - px(ax));
                if (e.label) labels.push(<Label key={`ar${k}`} x={(px(ax) + px(bx)) / 2} y={(py(ay) + py(by)) / 2 - 36} text={e.label} color={col(e.color, C.chili)} o={o} />);
                const cc = col(e.color, C.chili);
                return d <= 0 ? null : <g key={k} style={{ filter: `drop-shadow(0 0 10px ${cc})` }}>
                  <line x1={px(ax)} y1={py(ay)} x2={x2} y2={y2} stroke={cc} strokeWidth={12} strokeLinecap="round" strokeDasharray="30 18" strokeDashoffset={-t * 60} />
                  <polygon points={`${x2 + Math.cos(ang) * 22},${y2 + Math.sin(ang) * 22} ${x2 + Math.cos(ang + 2.4) * 26},${y2 + Math.sin(ang + 2.4) * 26} ${x2 + Math.cos(ang - 2.4) * 26},${y2 + Math.sin(ang - 2.4) * 26}`} fill={cc} />
                </g>;
              }
              case "slab": {  // a tectonic plate: a thick band from `from` to `to` that slides along itself
                const [ax, ay] = e.from || [0, 30], [bx, by] = e.to || [60, 0], th = sh(e.thick ?? 8), d = grow(t0, 1.0);
                const x1 = px(ax), y1 = py(ay), x2 = px(ax + (bx - ax) * d), y2 = py(ay + (by - ay) * d);
                const L = Math.hypot(x2 - x1, y2 - y1) || 1, nx = -(y2 - y1) / L * th, ny = (x2 - x1) / L * th;
                const cc = col(e.color, C.teal);
                if (e.label) labels.push(<Label key={`sl${k}`} x={(px(ax) + px(bx)) / 2 + (e.label_dx ?? 0)} y={(py(ay) + py(by)) / 2 - 30 + (e.label_dy ?? 0)} text={e.label} color={cc} o={o} />);
                const ang = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;
                return d <= 0 ? null : <g key={k} opacity={0.95}>
                  <polygon points={`${x1},${y1} ${x2},${y2} ${x2 + nx},${y2 + ny} ${x1 + nx},${y1 + ny}`} fill="#4a6b78" stroke={cc} strokeWidth={4} />
                  {Array.from({ length: 7 }).map((_, i) => {
                    const u = ((t - t0) * 0.12 + i / 7) % 1, cx = x1 + (x2 - x1) * u + nx / 2, cy = y1 + (y2 - y1) * u + ny / 2;
                    return u > d ? null : <path key={i} d="M -14 -16 L 6 0 L -14 16" stroke={cc} strokeWidth={7} fill="none" strokeLinecap="round" transform={`translate(${cx} ${cy}) rotate(${ang})`} />;
                  })}
                </g>;
              }
              case "magma": {  // glowing molten rock rising along `points` (first point = the source deep down)
                const pts: number[][] = e.points || [[50, 0], [50, 40]], d = grow(t0, e.secs ?? 1.6), w = (e.width ?? 3) * 10.8;
                const segs = pts.slice(1).map((q, i) => Math.hypot(px(q[0]) - px(pts[i][0]), py(q[1]) - py(pts[i][1])));
                const tot = segs.reduce((a, b) => a + b, 0) || 1;
                const dpath = pts.map((q, i) => `${i ? "L" : "M"} ${px(q[0])} ${py(q[1])}`).join(" ");
                const glow = 0.75 + 0.25 * Math.sin(t * 5);
                if (e.label) labels.push(<Label key={`mg${k}`} x={px(pts[0][0]) + (e.label_dx ?? 0)} y={py(pts[0][1]) + 80} text={e.label} color={col(e.color, C.saffron)} o={o} />);
                return d <= 0 ? null : <g key={k} style={{ filter: `drop-shadow(0 0 ${18 * glow}px #ff6a1f)` }}>
                  {e.chamber !== false && <ellipse cx={px(pts[0][0])} cy={py(pts[0][1])} rx={(e.chamber_w ?? 10) * 10.8 * Math.min(1, d * 3)} ry={sh(e.chamber_h ?? 5) * Math.min(1, d * 3)} fill="url(#dlava)" />}
                  <path d={dpath} stroke="url(#dlava)" strokeWidth={w} fill="none" strokeLinecap="round" strokeLinejoin="round" strokeDasharray={`${tot * d} ${tot + 10}`} />
                  <path d={dpath} stroke="#ffe7a0" strokeWidth={w * 0.25} fill="none" strokeLinecap="round" strokeDasharray={`28 22`} strokeDashoffset={t * 90} opacity={0.8 * d} />
                </g>;
              }
              case "plume": {  // eruption at a vent: glow, lava spatter and a rising ash cloud
                const x = px(e.x ?? 50), y = e.y != null ? py(e.y) : gx(e.x ?? 50), s = e.size ?? 1;
                if (e.label) labels.push(<Label key={`pl${k}`} x={x + (e.label_dx ?? 0)} y={y - 330 * s} text={e.label} color={col(e.color, C.chili)} o={o} />);
                if (t < t0) return null;
                const tt = t - t0;
                return <g key={k}>
                  <circle cx={x} cy={y} r={40 * s * (0.8 + 0.2 * Math.sin(t * 7))} fill="#ff8a1f" opacity={0.8 * o} style={{ filter: "blur(8px)" }} />
                  {Array.from({ length: 9 }).map((_, i) => {
                    const ph = (tt * 0.35 + i / 9) % 1, dx = (rnd(i + k) - 0.5) * 160 * s * ph + Math.sin(t + i) * 10;
                    return <circle key={i} cx={x + dx} cy={y - 40 * s - ph * 300 * s} r={(26 + 70 * ph) * s} fill={ph < 0.15 ? "#8a7f7a" : "#6e6764"} opacity={o * (1 - ph) * 0.9} />;
                  })}
                  {Array.from({ length: 8 }).map((_, i) => {
                    const ph = (tt * 0.9 + i / 8) % 1, a = (rnd(i * 3 + k) - 0.5) * 1.6;
                    return <circle key={`sp${i}`} cx={x + Math.sin(a) * 120 * s * ph} cy={y - (Math.cos(a) * 170 * ph - 140 * ph * ph) * s} r={7 * s} fill="#ffb347" opacity={o * (1 - ph)} />;
                  })}
                </g>;
              }
              case "sun": {  // a big sun with turning rays; `beams` true sends light shafts down into the water
                const x = px(e.x ?? 80), y = py(e.y ?? (HI - (HI - LO) * 0.12)), r = 46 * (e.size ?? 1) * (0.6 + 0.4 * o), sp = t * 18;
                if (e.label) labels.push(<Label key={`su${k}`} x={x} y={y + r + 70} text={e.label} color={C.gold} o={o} />);
                const wl = wide ? py(levelOf(wide.e, wide.k)) : YBOT - 80;
                return <g key={k} opacity={o}>
                  {e.beams && [-0.5, -0.2, 0.1, 0.4].map((d, i) => <polygon key={i} points={`${x},${y} ${x - 260 + i * 120 + d * 40},${wl + 60} ${x - 200 + i * 120 + d * 40},${wl + 60}`} fill="rgba(255,220,120,0.16)" opacity={0.6 + 0.4 * Math.sin(t * 2 + i)} />)}
                  {Array.from({ length: 12 }).map((_, i) => { const a = (i * 30 + sp) * Math.PI / 180; return <line key={i} x1={x + Math.cos(a) * r * 1.25} y1={y + Math.sin(a) * r * 1.25} x2={x + Math.cos(a) * r * 1.7} y2={y + Math.sin(a) * r * 1.7} stroke={C.gold} strokeWidth={8} strokeLinecap="round" />; })}
                  <circle cx={x} cy={y} r={r} fill="#ffd34d" style={{ filter: "drop-shadow(0 0 30px rgba(255,200,60,.8))" }} />
                </g>;
              }
              case "fish": {  // a shoal swimming in the first water body (or x0..x1 at `level`); `eat` = plankton dots vanish as they pass
                const w = wide?.e; const lv = e.level ?? (wide ? levelOf(w, wide.k) : 40);
                const xa = e.x0 ?? (w?.x0 ?? 20), xb = e.x1 ?? (w?.x1 ?? 80), n = e.count ?? 6, top = py(lv) + 30, bot = top + Math.max(40, sh(Math.max(4, lv - groundY(g, (xa + xb) / 2)))) - 40;
                if (e.label) labels.push(<Label key={`fi${k}`} x={px((xa + xb) / 2)} y={py(lv) - 40} text={e.label} color={col(e.color, C.gold)} o={o} />);
                const items: React.ReactNode[] = [];
                if (e.eat) for (let i = 0; i < 26; i++) { const xx = px(xa) + (px(xb) - px(xa)) * rnd(i * 3), yy = top + (bot - top) * rnd(i * 5 + 1); const gone = clamp((t - t0 - rnd(i) * 2.5) / 0.3); items.push(<circle key={"p" + i} cx={xx} cy={yy} r={5} fill="#9be36a" opacity={(1 - gone) * 0.9} />); }
                for (let i = 0; i < n; i++) {
                  const sp = 0.10 + 0.05 * rnd(i + 9), u = ((t - t0) * sp + rnd(i)) % 1, dir = i % 2 ? -1 : 1;
                  const xx = dir > 0 ? px(xa) + (px(xb) - px(xa)) * u : px(xb) - (px(xb) - px(xa)) * u, yy = top + (bot - top) * (0.15 + 0.7 * rnd(i + 4)) + Math.sin(t * 3 + i) * 6, s = 0.8 + 0.5 * rnd(i + 2);
                  const wig = Math.sin(t * 10 + i) * 6;
                  items.push(<g key={"f" + i} transform={`translate(${xx} ${yy}) scale(${dir * s} ${s})`} opacity={o}>
                    <path d={`M -34 0 L -52 ${-14 + wig * 0.3} L -50 ${14 + wig * 0.3} Z`} fill="#e9a23b" />
                    <ellipse cx={0} cy={0} rx={36} ry={15} fill="#f2b84b" stroke="#9a5a12" strokeWidth={2.5} />
                    <circle cx={20} cy={-4} r={3.5} fill="#1b1b1b" />
                  </g>);
                }
                return <g key={k}>{items}</g>;
              }
              case "algae": {  // green bloom spreading through the water from `at`
                const w = wide?.e; const lv = wide ? levelOf(w, wide.k) : 40;
                const xa = e.x0 ?? (w?.x0 ?? 20), xb = e.x1 ?? (w?.x1 ?? 80), d = grow(t0, 2.0), top = py(lv) + 8;
                if (e.label) labels.push(<Label key={`al${k}`} x={px((xa + xb) / 2)} y={top - 50} text={e.label} color={C.leaf} o={o} />);
                return <g key={k}>{Array.from({ length: 60 }).map((_, i) => { const on = rnd(i + 11) < d; const xx = px(xa) + (px(xb) - px(xa)) * rnd(i * 7), yy = top + 10 + 90 * rnd(i * 13); return on ? <circle key={i} cx={xx + Math.sin(t + i) * 4} cy={yy} r={6 + 8 * rnd(i)} fill="#5fd15a" opacity={0.55} /> : null; })}</g>;
              }
              case "bubbles": {  // oxygen bubbles rising through the water, optional label (e.g. "OXYGEN")
                const w = wide?.e; const lv = wide ? levelOf(w, wide.k) : 40;
                const xa = e.x0 ?? (w?.x0 ?? 20), xb = e.x1 ?? (w?.x1 ?? 80), top = py(lv), bot = top + 160;
                if (e.label) labels.push(<Label key={`bu${k}`} x={px((xa + xb) / 2)} y={top - 50} text={e.label} color={C.sky} o={o} />);
                return <g key={k} opacity={o}>{Array.from({ length: 22 }).map((_, i) => { const u = ((t - t0) * 0.5 + rnd(i)) % 1; const xx = px(xa) + (px(xb) - px(xa)) * rnd(i * 3 + 2) + Math.sin(t * 3 + i) * 5; return <circle key={i} cx={xx} cy={bot - (bot - top) * u} r={4 + 5 * rnd(i + 1)} fill="none" stroke="rgba(220,245,255,0.9)" strokeWidth={3} />; })}</g>;
              }
              case "solar": {  // a row of solar panels on the ground at x, catching light
                const x = px(e.x ?? 50), y = gx(e.x ?? 50), n = e.count ?? 3;
                if (e.label) labels.push(<Label key={`so${k}`} x={x} y={y - 140} text={e.label} color={C.gold} o={o} />);
                return <g key={k} opacity={o}>{Array.from({ length: n }).map((_, i) => <g key={i} transform={`translate(${x + (i - (n - 1) / 2) * 90} ${y}) scale(${0.6 + 0.4 * o})`}>
                  <line x1={0} y1={0} x2={0} y2={-40} stroke="#555" strokeWidth={6} />
                  <polygon points="-40,-40 40,-40 30,-80 -30,-80" fill="#1d3f8a" stroke="#cfd8e8" strokeWidth={3} />
                  <line x1={-35} y1={-60} x2={35} y2={-60} stroke="#cfd8e8" strokeWidth={2} /><line x1={0} y1={-40} x2={0} y2={-80} stroke="#cfd8e8" strokeWidth={2} />
                  <polygon points="-10,-80 10,-80 0,-40" fill="rgba(255,255,255,0.25)" opacity={0.5 + 0.5 * Math.sin(t * 3 + i)} />
                </g>)}</g>;
              }
              case "hedge": {  // a living thorn hedge (ber, babool, prickly pear) from x0 to x1 that grows up on `at`
                const x0 = e.x0 ?? 30, x1 = e.x1 ?? 70, H = sh(e.height ?? 14), d = grow(t0, 1.4), n = Math.max(4, Math.round((x1 - x0) / 2.2));
                if (e.label) labels.push(<Label key={`he${k}`} x={px((x0 + x1) / 2)} y={gx((x0 + x1) / 2) - H * d - 40} text={e.label} color={col(e.color, C.leaf)} o={o} />);
                const bush: React.ReactNode[] = [], thorns: React.ReactNode[] = [];
                for (let i = 0; i < n; i++) {
                  const u = (i + 0.5) / n, x = px(x0 + (x1 - x0) * u), base = gx(x0 + (x1 - x0) * u), sw = Math.sin(t * 1.4 + i) * 3;
                  const hh = H * d * (0.82 + 0.3 * rnd(i + k)), r = Math.max(22, (px(x1) - px(x0)) / n * 0.9);
                  bush.push(<g key={i}>
                    <path d={`M ${x} ${base} L ${x + sw} ${base - hh * 0.55}`} stroke="#5a3a1c" strokeWidth={8} />
                    <ellipse cx={x + sw} cy={base - hh * 0.45} rx={r * 1.05} ry={hh * 0.5} fill="#2f6b2a" />
                    <ellipse cx={x + sw - r * 0.3} cy={base - hh * 0.62} rx={r * 0.8} ry={hh * 0.36} fill="#3f8a34" />
                    <ellipse cx={x + sw + r * 0.35} cy={base - hh * 0.78} rx={r * 0.6} ry={hh * 0.24} fill="#57a845" />
                  </g>);
                  if (d > 0.4) for (let j = 0; j < 5; j++) {
                    const a = rnd(i * 7 + j) * Math.PI * 2, rr = 0.6 + 0.4 * rnd(i + j * 3), cx = x + sw + Math.cos(a) * r * rr, cy = base - hh * 0.5 + Math.sin(a) * hh * 0.45 * rr;
                    thorns.push(<line key={`${i}-${j}`} x1={cx} y1={cy} x2={cx + Math.cos(a) * 16} y2={cy + Math.sin(a) * 16} stroke="#e8dcb0" strokeWidth={3} strokeLinecap="round" opacity={clamp((d - 0.4) * 2)} />);
                  }
                  if (e.cactus !== false && i % 3 === 1) bush.push(<g key={`c${i}`} opacity={d}>
                    <ellipse cx={x + r * 0.5} cy={base - hh * 0.25} rx={14} ry={26} fill="#6fae4a" stroke="#3f6b2a" strokeWidth={3} transform={`rotate(-18 ${x + r * 0.5} ${base - hh * 0.25})`} />
                    <ellipse cx={x + r * 0.75} cy={base - hh * 0.5} rx={12} ry={22} fill="#7cc052" stroke="#3f6b2a" strokeWidth={3} transform={`rotate(20 ${x + r * 0.75} ${base - hh * 0.5})`} />
                  </g>);
                }
                return <g key={k}>{bush}{thorns}</g>;
              }
              case "person": {  // people standing or walking: kind guard (turban + lathi) / traveller (bundle) / villager; count in a row
                const n = Math.max(1, Math.min(8, e.count ?? 1)), gap = e.spacing ?? 6, s = (e.size ?? 1) * (0.7 + 0.3 * o);
                const walking = e.to_x != null, u = walking ? clamp((t - t0) / Math.max(1, e.secs ?? 4)) : 0;
                const xs = Array.from({ length: n }).map((_, i) => (e.x ?? 50) + (i - (n - 1) / 2) * gap + (walking ? (e.to_x - (e.x ?? 50)) * u : 0));
                if (e.label) labels.push(<Label key={`pe${k}`} x={px(xs.reduce((a, b) => a + b, 0) / n)} y={gx(xs[0]) - (ROLE_NAMES.includes(e.kind || "") ? 215 : 175) * s} text={e.label} color={col(e.color, C.saffron)} o={o} />);
                const kind = e.kind || "villager";
                if (ROLE_NAMES.includes(kind)) {  // role characters (Dec 31): mughal, british_king, farmer, doctor; `pose` walk|talk|point|stand
                  const pose = walking && u < 1 ? "walk" : (e.pose ?? "stand");
                  return <g key={k} opacity={o}>{xs.map((x, i) => {
                    const X = px(x), Y = gx(x), dir = walking && e.to_x < (e.x ?? 50) ? -1 : 1;
                    return <g key={i} transform={`translate(${X} ${Y}) scale(${dir * s * 0.26} ${s * 0.26})`}><RoleFigure role={kind} t={t - t0 + i * 0.3} pose={pose} /></g>;
                  })}</g>;
                }
                const cloth = kind === "guard" ? "#c0392b" : kind === "traveller" ? "#d9a441" : "#f2efe8";
                return <g key={k} opacity={o}>{xs.map((x, i) => {
                  const X = px(x), Y = gx(x), leg = walking && u < 1 ? Math.sin((t - t0) * 8 + i) * 10 : 0, dir = walking && e.to_x < (e.x ?? 50) ? -1 : 1;
                  return <g key={i} transform={`translate(${X} ${Y}) scale(${dir * s} ${s})`}>
                    <g stroke="#3a2a1f" strokeWidth={8} strokeLinecap="round"><line x1={0} y1={-50} x2={-8 + leg} y2={0} /><line x1={0} y1={-50} x2={8 - leg} y2={0} /></g>
                    <path d="M -16 -50 L -12 -100 L 12 -100 L 16 -50 Z" fill={cloth} stroke="#3a2a1f" strokeWidth={3} />
                    <circle cx={0} cy={-114} r={14} fill="#8a5a3c" />
                    {kind === "guard" && <><path d="M -16 -118 Q 0 -140 16 -118 Z" fill="#f2efe8" stroke="#3a2a1f" strokeWidth={2} /><line x1={20} y1={-130} x2={20} y2={0} stroke="#6b4426" strokeWidth={6} /><line x1={12} y1={-88} x2={20} y2={-80} stroke="#3a2a1f" strokeWidth={6} /></>}
                    {kind === "traveller" && <><circle cx={-18} cy={-140} r={16} fill="#e8d6a8" stroke="#6b4426" strokeWidth={3} /><line x1={-12} y1={-100} x2={-16} y2={-126} stroke="#3a2a1f" strokeWidth={6} /></>}
                  </g>;
                })}</g>;
              }
              case "cart": {  // a bullock cart rolling from x to to_x; load "salt" (white heap) or "sacks"
                const xa = e.x ?? 15, xb = e.to_x ?? xa, u = clamp((t - t0) / Math.max(1, e.secs ?? 4)), x = xa + (xb - xa) * u, X = px(x), Y = gx(x), s = (e.size ?? 1) * (0.7 + 0.3 * o);
                const dir = xb < xa ? -1 : 1, spin = (xb - xa) * u * 25;
                if (e.label) labels.push(<Label key={`ca${k}`} x={X} y={Y - 190 * s} text={e.label} color={col(e.color, C.gold)} o={o} />);
                return <g key={k} opacity={o} transform={`translate(${X} ${Y}) scale(${dir * s} ${s})`}>
                  {/* bullock */}
                  <ellipse cx={95} cy={-58} rx={42} ry={24} fill="#d8cfc0" stroke="#5a4a3a" strokeWidth={3} />
                  <circle cx={140} cy={-70} r={15} fill="#d8cfc0" stroke="#5a4a3a" strokeWidth={3} /><path d="M 134 -84 l -6 -14 M 146 -84 l 6 -14" stroke="#5a4a3a" strokeWidth={4} />
                  {[70, 82, 108, 120].map((lx, i) => <line key={i} x1={lx} y1={-40} x2={lx + (u < 1 && xb !== xa ? Math.sin(t * 8 + i) * 6 : 0)} y2={0} stroke="#5a4a3a" strokeWidth={6} />)}
                  <line x1={40} y1={-50} x2={80} y2={-58} stroke="#6b4426" strokeWidth={6} />
                  {/* cart */}
                  <rect x={-60} y={-80} width={100} height={30} fill="#9a6a3a" stroke="#5a3a1c" strokeWidth={3} />
                  {e.load === "salt" && <path d="M -56 -80 Q -10 -130 36 -80 Z" fill="#f7f7f2" stroke="#c8c8c0" strokeWidth={3} />}
                  {e.load === "sacks" && [-40, -10, 18].map((sx, i) => <rect key={i} x={sx} y={-112} width={26} height={32} rx={8} fill="#e8d6a8" stroke="#8a6a3a" strokeWidth={3} />)}
                  <g transform={`rotate(${spin} -10 -34)`}><circle cx={-10} cy={-34} r={32} fill="none" stroke="#5a3a1c" strokeWidth={7} />
                    {[0, 45, 90, 135].map((a) => <line key={a} x1={-42} y1={-34} x2={22} y2={-34} stroke="#5a3a1c" strokeWidth={4} transform={`rotate(${a} -10 -34)`} />)}</g>
                </g>;
              }
              case "salt": {  // salt on the ground: kind "pile" (white heap that sparkles) or "sacks" (count, stamped SALT)
                const X = px(e.x ?? 50), Y = gx(e.x ?? 50), s = (e.size ?? 1) * (0.6 + 0.4 * o);
                if (e.label) labels.push(<Label key={`sa${k}`} x={X} y={Y - 150 * s} text={e.label} color={col(e.color, C.white)} o={o} />);
                if (e.kind === "sacks") {
                  const n = Math.max(1, Math.min(6, e.count ?? 3));
                  return <g key={k} opacity={o} transform={`translate(${X} ${Y}) scale(${s})`}>{Array.from({ length: n }).map((_, i) => {
                    const row = i < Math.ceil(n / 2) ? 0 : 1, col_ = row ? i - Math.ceil(n / 2) : i, cnt = row ? n - Math.ceil(n / 2) : Math.ceil(n / 2);
                    const sx = (col_ - (cnt - 1) / 2) * 62, sy = -row * 58;
                    return <g key={i} transform={`translate(${sx} ${sy})`}><path d="M -28 0 Q -32 -50 -18 -60 L 18 -60 Q 32 -50 28 0 Z" fill="#efe6cf" stroke="#8a6a3a" strokeWidth={3} />
                      <text x={0} y={-22} textAnchor="middle" fontFamily={BLACK} fontSize={15} fill="#8a6a3a">SALT</text></g>;
                  })}</g>;
                }
                return <g key={k} opacity={o} transform={`translate(${X} ${Y}) scale(${s})`}>
                  <path d="M -90 0 Q -40 -95 0 -100 Q 40 -95 90 0 Z" fill="#fbfbf6" stroke="#cfd3d8" strokeWidth={4} />
                  {Array.from({ length: 6 }).map((_, i) => { const a = 0.5 + 0.5 * Math.sin(t * 4 + i * 1.7); return <path key={i} d="M 0 -9 L 2 -2 L 9 0 L 2 2 L 0 9 L -2 2 L -9 0 L -2 -2 Z" fill="#ffffff" opacity={a} transform={`translate(${-55 + i * 22} ${-30 - 40 * rnd(i + 3)}) scale(${0.6 + a * 0.6})`} />; })}
                </g>;
              }
              case "label":
                labels.push(<Label key={`la${k}`} x={px(e.x ?? 50)} y={py(e.y ?? 80)} text={e.text || e.label || ""} color={c} o={o} size={e.size ?? 36} />);
                return null;
              default: return null;
            }
          })}
        </g></g>
        <rect x={0} y={YTOP - 140} width={1080} height={YBOT - YTOP + 190} rx={36} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth={4} />
        {placeLabels()}
      </g>
    </svg>
  );
};

// A big stamp word can sit on any studio scene
export const Stamp = ({ text, t0 }: { text: string; t0: number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = spring({ frame: f - t0 * fps, fps, config: { damping: 10, stiffness: 220 } });
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <g transform={`translate(540 ${YTOP - 60}) rotate(-5) scale(${1.8 - 0.8 * s})`} opacity={clamp(s * 1.5)}>
        <rect x={-380} y={-58} width={760} height={116} rx={18} fill="rgba(5,10,24,0.8)" stroke={C.saffron} strokeWidth={8} />
        <text x={0} y={22} textAnchor="middle" fontFamily={BLACK} fontSize={60} fill={C.saffron}>{text}</text>
      </g>
    </svg>
  );
};
