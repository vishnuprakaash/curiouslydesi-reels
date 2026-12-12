import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { C, XBOLD, clamp, col, easeOut } from "../theme";

// Top-down (bird's-eye) view of a patchwork of walled fields with canals between them.
// Can start as a lake that is walled off and drained, show pumps spraying water out into the canals,
// boats on the canals, salt water tinting the canals, and labels on blocks.
type Lbl = { text: string; r?: number; c?: number; at?: string; color?: string };
export type AerialProps = {
  rows?: number; cols?: number; lake?: boolean; walls_at?: string; drain_at?: string; pumps_at?: string;
  salt_at?: string; boats?: number; labels?: Lbl[]; highlight?: number[]; tilt?: number; crop?: string;
};

const TOP = 470, BOT = 1230, L = 0, R = 1080;
const rnd = (i: number) => { const v = Math.sin(i * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

export const Aerial = (p: AerialProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const rows = p.rows ?? 3, cols = p.cols ?? 3, gap = 46, pad = 70;
  const W = R - L - 2 * pad, H = BOT - TOP - 2 * pad;
  const bw = (W - gap * (cols - 1)) / cols, bh = (H - gap * (rows - 1)) / rows;
  const bx = (c: number) => L + pad + c * (bw + gap), by = (r: number) => TOP + pad + r * (bh + gap);
  const wallT = p.walls_at ? p.at(p.walls_at, 0.6) : -1, wall = p.lake ? easeOut((t - wallT) / 1.4) : 1;
  const drainT = p.drain_at ? p.at(p.drain_at, 1.6) : -1, lakeO = p.lake ? 1 - easeOut((t - drainT) / 2.2) : 0;
  const pumpT = p.pumps_at ? p.at(p.pumps_at, 0.8) : -1;
  const saltO = p.salt_at ? easeOut((t - p.at(p.salt_at, 1.0)) / 1.5) : 0;
  const tilt = p.tilt ?? 6, drift = 1.04 + 0.05 * easeOut(t / 6);
  const per = 2 * (bw + bh);
  const labels: React.ReactElement[] = [];
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs>
        <clipPath id="aband"><rect x={0} y={TOP} width={1080} height={BOT - TOP} rx={36} /></clipPath>
        <pattern id="rice" width="18" height="18" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
          <rect width="18" height="18" fill={p.crop === "wheat" ? "#c9b25a" : "#58b947"} />
          <line x1="0" y1="0" x2="0" y2="18" stroke={p.crop === "wheat" ? "#e2cd77" : "#7fd765"} strokeWidth="7" />
        </pattern>
      </defs>
      <g clipPath="url(#aband)">
        <g transform={`translate(540 ${(TOP + BOT) / 2}) rotate(${-tilt}) scale(${drift * 1.12}) translate(-540 ${-(TOP + BOT) / 2})`}>
          {/* canals / lake water everywhere underneath */}
          <rect x={-200} y={TOP - 200} width={1480} height={BOT - TOP + 400} fill="#2f8fc4" />
          {Array.from({ length: 26 }).map((_, i) => (
            <path key={i} d={`M ${-200 + rnd(i) * 1480} ${TOP - 100 + rnd(i + 5) * (BOT - TOP + 200)} q 20 -8 40 0 t 40 0`}
              stroke="rgba(255,255,255,0.35)" strokeWidth={4} fill="none" transform={`translate(${(t * 14 + i * 7) % 60} 0)`} />
          ))}
          <rect x={-200} y={TOP - 200} width={1480} height={BOT - TOP + 400} fill={C.chili} opacity={0.45 * saltO} />
          {Array.from({ length: rows * cols }).map((_, k) => {
            const r = Math.floor(k / cols), c = k % cols, x = bx(c), y = by(r);
            const hi = p.highlight && p.highlight[0] === r && p.highlight[1] === c;
            return (
              <g key={k}>
                <rect x={x} y={y} width={bw} height={bh} fill="url(#rice)" opacity={p.lake ? clamp(1 - lakeO * 1.2 + 0.0) : 1} />
                {/* mud wall (bund) drawn around the block */}
                <rect x={x - 6} y={y - 6} width={bw + 12} height={bh + 12} fill="none" stroke="#7a4a24" strokeWidth={14} rx={6}
                  strokeDasharray={`${per * wall} ${per}`} />
                {hi && <rect x={x - 14} y={y - 14} width={bw + 28} height={bh + 28} fill="none" stroke={C.saffron} strokeWidth={6} rx={10}
                  opacity={0.6 + 0.4 * Math.sin(t * 5)} />}
                {/* pump on the block edge spraying into the canal */}
                {pumpT >= 0 && t > pumpT && (
                  <g>
                    <circle cx={x + bw} cy={y + bh / 2} r={16} fill="#3d4a5f" stroke="#c9d3e0" strokeWidth={3} />
                    {[0, 1, 2, 3].map((i) => {
                      const ph = ((t - pumpT) * 1.5 + i / 4 + k * 0.13) % 1;
                      return <circle key={i} cx={x + bw + 14 + ph * gap * 0.9} cy={y + bh / 2 + Math.sin(ph * 3.1) * -10} r={7 * (1 - ph) + 2} fill="#bfe9ff" opacity={1 - ph} />;
                    })}
                  </g>
                )}
              </g>
            );
          })}
          {/* lake covering the fields before drainage */}
          {p.lake && lakeO > 0.01 && Array.from({ length: rows * cols }).map((_, k) => {
            const r = Math.floor(k / cols), c = k % cols;
            return <rect key={`l${k}`} x={bx(c)} y={by(r)} width={bw} height={bh} fill="#2f8fc4" opacity={lakeO} />;
          })}
          {/* boats along the horizontal canals */}
          {Array.from({ length: p.boats ?? 0 }).map((_, i) => {
            const r = i % Math.max(1, rows - 1), y = by(r) + bh + gap / 2, u = ((t / 9 + rnd(i)) % 1);
            const x = L - 60 + u * (R - L + 120);
            return <g key={`b${i}`} transform={`translate(${x} ${y})`}><ellipse rx={30} ry={11} fill="#7a4a24" /><rect x={-10} y={-6} width={20} height={12} fill="#e8c98a" /></g>;
          })}
        </g>
      </g>
      <rect x={0} y={TOP} width={1080} height={BOT - TOP} rx={36} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth={4} />
      {(p.labels || []).map((l, i) => {
        const o = easeOut((t - p.at(l.at, 0.5 + i * 0.3)) / 0.5); if (o <= 0.01) return null;
        const r = l.r ?? 0, c = l.c ?? 0, cx = Math.min(Math.max(bx(c) + bw / 2, 180), 900), cy = by(r) + bh / 2;
        const w = l.text.length * 23 + 40, cc = col(l.color, C.white);
        return <g key={`t${i}`} opacity={o}><rect x={cx - w / 2} y={cy - 36} width={w} height={52} rx={14} fill="rgba(5,10,24,0.75)" stroke={cc} strokeWidth={3} />
          <text x={cx} y={cy + 2} textAnchor="middle" fontFamily={XBOLD} fontSize={36} fill={cc}>{l.text.toUpperCase()}</text></g>;
      })}
      {labels}
    </svg>
  );
};
