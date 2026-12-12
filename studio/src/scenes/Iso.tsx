import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { C, XBOLD, clamp, col, easeOut } from "../theme";

// 3D-style isometric block world drawn from a character grid. Each character is one tile:
//   S sea   K lake (can be drained into fields)   C canal/river   F field (rice)   R ripe field
//   W wall/embankment (rises)   L land   H house   P palm   G gate (closes)   U pump (sprays)   M hill
// Animations: walls_at (walls rise), drain_at (lake tiles drain and turn to fields), salt_at (water
// turns red), gate_at, pumps_at; plus a slow orbit-like drift. Labels sit on tiles: [{text, r, c, at}].
type Lbl = { text: string; r: number; c: number; at?: string; color?: string };
export type IsoProps = { grid?: string[]; walls_at?: string; drain_at?: string; salt_at?: string; gate_at?: string; pumps_at?: string; labels?: Lbl[]; night?: boolean };

const TOP = 470, BOT = 1230;
const rnd = (i: number) => { const v = Math.sin(i * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };
const shade = (hex: string, k: number) => {
  const n = parseInt(hex.slice(1), 16), r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return `rgb(${Math.round(r * k)},${Math.round(g * k)},${Math.round(b * k)})`;
};

export const Iso = (p: IsoProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const grid = (p.grid && p.grid.length ? p.grid : ["SSCWFFF", "SSCWFFF", "SSCWFFF"]).map((r) => r.padEnd(Math.max(...(p.grid || ["x"]).map((q) => q.length)), "L"));
  const rows = grid.length, cols = grid[0].length;
  const tw = Math.min(1000 * 2 / (rows + cols), (BOT - TOP - 160) * 4 / (rows + cols), 190), th = tw / 2, U = tw * 0.42; // tile size, one height unit
  const cx = 540 - (cols - rows) * tw / 4, cy = (TOP + BOT) / 2 + 30;
  const iso = (r: number, c: number, h: number) => ({ x: cx + (c - r) * tw / 2, y: cy - (rows + cols) * th / 4 + (c + r) * th / 2 - h * U });
  const wallT = p.walls_at ? p.at(p.walls_at, 0.6) : -9, wall = easeOut((t - wallT) / 1.2);
  const drainT = p.drain_at ? p.at(p.drain_at, 1.5) : -9, drained = easeOut((t - drainT) / 2.0);
  const saltO = p.salt_at ? easeOut((t - p.at(p.salt_at, 1)) / 1.4) : 0;
  const gateT = p.gate_at ? p.at(p.gate_at, 1) : -9, gate = easeOut((t - gateT) / 1.0);
  const pumpT = p.pumps_at ? p.at(p.pumps_at, 0.8) : 1e9;
  const water = (base: string) => saltO > 0 ? `color-mix(in srgb, ${base} ${Math.round(100 - 55 * saltO)}%, ${C.chili})` : base;
  const tiles: React.ReactElement[] = [];
  const box = (k: string, r: number, c: number, h: number, top: string, side: string, extra?: React.ReactNode) => {
    const a = iso(r, c, h), b = iso(r, c + 1, h), d = iso(r + 1, c + 1, h), e = iso(r + 1, c, h);
    const b0 = iso(r, c + 1, -0.6), d0 = iso(r + 1, c + 1, -0.6), e0 = iso(r + 1, c, -0.6);
    tiles.push(<g key={k}>
      <polygon points={`${e.x},${e.y} ${d.x},${d.y} ${d0.x},${d0.y} ${e0.x},${e0.y}`} fill={shade(side, 0.78)} />
      <polygon points={`${d.x},${d.y} ${b.x},${b.y} ${b0.x},${b0.y} ${d0.x},${d0.y}`} fill={shade(side, 0.6)} />
      <polygon points={`${a.x},${a.y} ${b.x},${b.y} ${d.x},${d.y} ${e.x},${e.y}`} fill={top} stroke="rgba(0,0,0,0.12)" strokeWidth={1.5} />
      {extra}
    </g>);
  };
  for (let s = 0; s < rows + cols - 1; s++) for (let r = 0; r < rows; r++) {
    const c = s - r; if (c < 0 || c >= cols) continue;
    const ch = grid[r][c], k = `${r}-${c}`, mid = iso(r + 0.5, c + 0.5, 0);
    const ripple = (h: number) => <path d={`M ${mid.x - tw * 0.2} ${mid.y - h * U + Math.sin(t * 2 + r + c) * 2} q ${tw * 0.1} -5 ${tw * 0.2} 0 t ${tw * 0.2} 0`} stroke="rgba(255,255,255,0.45)" strokeWidth={3} fill="none" />;
    const plants = (h: number, ripe: boolean) => <g>{Array.from({ length: 5 }).map((_, i) => {
      const q = iso(r + 0.2 + rnd(i + r * 7) * 0.6, c + 0.2 + rnd(i + c * 11) * 0.6, h), sw = Math.sin(t * 2 + i + c) * 3;
      return <path key={i} d={`M ${q.x} ${q.y} q ${sw} -10 ${sw * 2} -${tw * 0.16}`} stroke={ripe ? "#e2c25a" : "#7fe06a"} strokeWidth={4} fill="none" strokeLinecap="round" />;
    })}</g>;
    switch (ch) {
      case "S": box(k, r, c, 0.75, water("#2f8fe0"), "#1d5fa8", ripple(0.75)); break;
      case "C": box(k, r, c, 0.75, water("#3fb4d6"), "#1f7896", ripple(0.75)); break;
      case "K": {
        const h = 0.75 - 0.75 * drained;
        if (drained < 0.99) box(k, r, c, h, water("#3fb4d6"), "#1f7896", ripple(h));
        else box(k, r, c, 0, "#58b947", "#6b4426", plants(0, false));
        break;
      }
      case "F": box(k, r, c, 0, "#58b947", "#6b4426", plants(0, false)); break;
      case "R": box(k, r, c, 0, "#c9a83c", "#6b4426", plants(0, true)); break;
      case "W": box(k, r, c, 0.2 + 1.0 * (p.walls_at ? wall : 1), "#8a5a2b", "#7a4a24"); break;
      case "M": box(k, r, c, 2.2, "#6f8f5a", "#5a4630"); break;
      case "G": {
        box(k, r, c, 0.75, water("#3fb4d6"), "#1f7896");
        const a = iso(r + 0.5, c, 0.75 + 1.6 - 1.4 * gate), b = iso(r + 0.5, c + 1, 0.75 + 1.6 - 1.4 * gate);
        tiles.push(<g key={`${k}g`}><line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#c9d3e0" strokeWidth={14} /><line x1={a.x} y1={a.y - 40} x2={a.x} y2={a.y + 40} stroke="#5b6475" strokeWidth={6} /><line x1={b.x} y1={b.y - 40} x2={b.x} y2={b.y + 40} stroke="#5b6475" strokeWidth={6} /></g>);
        break;
      }
      case "U": {
        box(k, r, c, 0, "#58b947", "#6b4426");
        const q = iso(r + 0.5, c + 0.5, 0.5);
        tiles.push(<g key={`${k}u`}><rect x={q.x - 20} y={q.y - 30} width={40} height={34} rx={6} fill="#3d4a5f" stroke="#c9d3e0" strokeWidth={3} />
          {t > pumpT && [0, 1, 2, 3].map((i) => { const ph = ((t - pumpT) * 1.4 + i / 4) % 1; return <circle key={i} cx={q.x - ph * tw * 0.7} cy={q.y - 34 - Math.sin(ph * 3.1) * 40 + ph * 20} r={7 * (1 - ph) + 2} fill="#bfe9ff" opacity={1 - ph} />; })}</g>);
        break;
      }
      case "H": {
        box(k, r, c, 0.4, "#7cc46a", "#6b4426");
        const q = iso(r + 0.5, c + 0.5, 0.4);
        tiles.push(<g key={`${k}h`}><rect x={q.x - 22} y={q.y - 36} width={44} height={34} fill="#f2e3c6" stroke="#6b4426" strokeWidth={2} /><polygon points={`${q.x - 30},${q.y - 34} ${q.x},${q.y - 60} ${q.x + 30},${q.y - 34}`} fill="#c0573a" /></g>);
        break;
      }
      case "P": {
        box(k, r, c, 0.4, "#7cc46a", "#6b4426");
        const q = iso(r + 0.5, c + 0.5, 0.4), sw = Math.sin(t * 1.5 + c) * 4;
        tiles.push(<g key={`${k}p`}><path d={`M ${q.x} ${q.y} q 8 -40 ${6 + sw} -80`} stroke="#8a5a2b" strokeWidth={7} fill="none" />
          {[-140, -90, -40, 10, 60].map((a, i) => { const rr = (a + sw * 3) * Math.PI / 180; return <path key={i} d={`M ${q.x + 6 + sw} ${q.y - 80} q ${Math.cos(rr) * 20} -14 ${Math.cos(rr) * 42} ${Math.sin(rr) * 18 + 14}`} stroke="#2f9e4b" strokeWidth={7} fill="none" strokeLinecap="round" />; })}</g>);
        break;
      }
      default: box(k, r, c, 0.4, "#7cc46a", "#6b4426");
    }
  }
  const drift = 1 + 0.05 * easeOut(t / 6), sway = Math.sin(t * 0.5) * 6;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs><clipPath id="iband"><rect x={0} y={TOP} width={1080} height={BOT - TOP} rx={36} /></clipPath>
        <linearGradient id="isky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={p.night ? "#0b1430" : "#9fd3ff"} /><stop offset="1" stopColor={p.night ? "#1b2a55" : "#e9f6ff"} /></linearGradient></defs>
      <g clipPath="url(#iband)">
        <rect x={0} y={TOP} width={1080} height={BOT - TOP} fill="url(#isky)" />
        <g transform={`translate(540 ${(TOP + BOT) / 2}) scale(${drift}) translate(${-540 + sway} ${-(TOP + BOT) / 2})`}>{tiles}</g>
      </g>
      <rect x={0} y={TOP} width={1080} height={BOT - TOP} rx={36} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth={4} />
      {(p.labels || []).map((l, i) => {
        const o = easeOut((t - p.at(l.at, 0.5 + i * 0.3)) / 0.5); if (o <= 0.01) return null;
        const q = iso(l.r + 0.5, l.c + 0.5, 1.6), cc = col(l.color, C.white), w = l.text.length * 23 + 40;
        const x = clamp(q.x, 60 + w / 2, 1020 - w / 2) as number, y = Math.max(TOP + 60, q.y - 30 * (i % 2));
        return <g key={i} opacity={o}><rect x={x - w / 2} y={y - 36} width={w} height={52} rx={14} fill="rgba(5,10,24,0.78)" stroke={cc} strokeWidth={3} />
          <text x={x} y={y + 2} textAnchor="middle" fontFamily={XBOLD} fontSize={36} fill={cc}>{l.text.toUpperCase()}</text></g>;
      })}
    </svg>
  );
};
