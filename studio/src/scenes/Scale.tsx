import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col } from "../theme";

// How big is it really? 2-4 things stand side by side on one ground line, drawn to the same scale,
// each rising on its word with a height tag. For analogies: "taller than Qutub Minar", "as long as
// three cricket pitches", "a person this small next to the wall".
// items: [{label, size, shape, tag?, color?, at?}]  size = real height in any one unit (metres...);
//   shape: person | tower | building | tree | bus | wall | ship | box | stack
// The tallest fills the frame; a person beside a huge thing becomes tiny, which is the point.
type Item = { label: string; size: number; shape?: string; tag?: string; color?: string; at?: string };
export type ScaleProps = { items?: Item[] };

const GROUND = 1150, MAXH = 560;

const Shape = ({ shape, x, w, h, c }: { shape: string; x: number; w: number; h: number; c: string }) => {
  const y = GROUND - h, s = "rgba(0,0,0,0.25)";
  switch (shape) {
    case "person": {
      const hr = h * 0.12;
      return <g fill={c}><circle cx={x} cy={y + hr} r={hr} /><path d={`M ${x - h * 0.13} ${y + hr * 2.3} h ${h * 0.26} l ${-h * 0.03} ${h * 0.4} h ${-h * 0.05} l -2 ${h * 0.34} h ${-h * 0.06} l -2 ${-h * 0.34} h ${-h * 0.05} Z`} /></g>;
    }
    case "tower": // a tapering fluted minaret with balconies
      return <g><path d={`M ${x - w * 0.5} ${GROUND} L ${x - w * 0.2} ${y + h * 0.04} L ${x + w * 0.2} ${y + h * 0.04} L ${x + w * 0.5} ${GROUND} Z`} fill={c} />
        {[0.25, 0.45, 0.62, 0.78].map((k, i) => <rect key={i} x={x - w * (0.5 - 0.3 * (1 - k)) - 6} y={GROUND - h * k} width={w * (1 - 0.6 * (1 - k)) + 12} height={8} fill={s} />)}
        <rect x={x - w * 0.12} y={y} width={w * 0.24} height={h * 0.05} fill={c} /></g>;
    case "tree":
      return <g><rect x={x - w * 0.08} y={GROUND - h * 0.4} width={w * 0.16} height={h * 0.4} fill="#7a5230" /><ellipse cx={x} cy={y + h * 0.32} rx={w * 0.5} ry={h * 0.34} fill={c} /></g>;
    case "bus":
      return <g><rect x={x - w / 2} y={y} width={w} height={h * 0.85} rx={h * 0.12} fill={c} />
        {Array.from({ length: 4 }).map((_, i) => <rect key={i} x={x - w / 2 + w * 0.07 + i * w * 0.23} y={y + h * 0.15} width={w * 0.18} height={h * 0.3} fill="rgba(10,20,48,0.8)" />)}
        <circle cx={x - w * 0.3} cy={GROUND - h * 0.1} r={h * 0.12} fill="#222" /><circle cx={x + w * 0.3} cy={GROUND - h * 0.1} r={h * 0.12} fill="#222" /></g>;
    case "ship":
      return <g><path d={`M ${x - w / 2} ${GROUND - h * 0.45} L ${x + w / 2} ${GROUND - h * 0.45} L ${x + w * 0.4} ${GROUND} L ${x - w * 0.45} ${GROUND} Z`} fill={c} />
        <rect x={x - w * 0.1} y={y} width={w * 0.35} height={h * 0.55} fill={c} opacity={0.85} /><rect x={x + w * 0.05} y={y - h * 0.12} width={w * 0.06} height={h * 0.14} fill={c} /></g>;
    case "building":
      return <g><rect x={x - w / 2} y={y} width={w} height={h} fill={c} />
        {Array.from({ length: Math.min(30, Math.floor(h / 40)) }).map((_, r) => [0.2, 0.5, 0.8].map((k, j) => <rect key={r + "-" + j} x={x - w / 2 + w * k - w * 0.08} y={y + 14 + r * 40} width={w * 0.16} height={20} fill="rgba(255,240,180,0.55)" />))}</g>;
    case "wall":
      return <g><rect x={x - w / 2} y={y} width={w} height={h} fill={c} />{Array.from({ length: Math.floor(h / 30) }).map((_, i) => <line key={i} x1={x - w / 2} x2={x + w / 2} y1={y + i * 30} y2={y + i * 30} stroke={s} strokeWidth={3} />)}</g>;
    case "stack":
      return <g>{Array.from({ length: Math.max(1, Math.floor(h / 26)) }).map((_, i) => <rect key={i} x={x - w / 2 + (i % 2) * 6} y={GROUND - (i + 1) * 26} width={w - 6} height={22} rx={4} fill={c} />)}</g>;
    default:
      return <rect x={x - w / 2} y={y} width={w} height={h} rx={8} fill={c} />;
  }
};

const WIDTH: Record<string, number> = { person: 0.34, tower: 0.22, tree: 0.7, bus: 2.6, ship: 3.2, building: 0.55, wall: 0.5, stack: 0.6, box: 0.8 };

export const Scale = ({ items = [], at }: ScaleProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const I = items.slice(0, 4), max = Math.max(...I.map((i) => i.size), 1), k = MAXH / max;
  const slot = 900 / Math.max(1, I.length);
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <line x1={40} x2={1040} y1={GROUND} y2={GROUND} stroke="rgba(255,255,255,0.4)" strokeWidth={5} />
      {I.map((it, i) => {
        const t0 = at(it.at, 0.3 + i * 0.7), s = spring({ frame: f - t0 * fps, fps, config: { damping: 13, stiffness: 120 } });
        if (s <= 0.005) return null;
        const shape = it.shape || "box", h = Math.max(14, it.size * k) * clamp(s, 0, 1.08), w = Math.min(slot * 0.85, Math.max(18, it.size * k * (WIDTH[shape] ?? 0.6)));
        const x = 90 + slot * (i + 0.5), c = col(it.color, [C.saffron, C.teal, C.gold, C.sky][i % 4]);
        const tagY = Math.max(470, GROUND - h - 26);
        return (
          <g key={i}>
            <Shape shape={shape} x={x} w={w} h={h} c={c} />
            <g opacity={clamp((s - 0.6) * 3)}>
              <line x1={x + w / 2 + 14} x2={x + w / 2 + 14} y1={GROUND} y2={GROUND - h} stroke="rgba(255,255,255,0.6)" strokeWidth={3} strokeDasharray="8 8" />
              {it.tag && <text x={x} y={tagY} textAnchor="middle" fontFamily={BLACK} fontSize={44} fill={c}>{it.tag.toUpperCase()}</text>}
            </g>
            <text x={x} y={GROUND + 56} textAnchor="middle" fontFamily={XBOLD} fontSize={it.label.length > 10 ? 28 : 34} fill={C.white}>{it.label.toUpperCase()}</text>
          </g>
        );
      })}
    </svg>
  );
};
