import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, col, easeOut } from "../theme";

// Vertical animated timeline: a glowing line grows downwards and each milestone pops in on its word,
// with a big year, a short label and an icon. items: [{year, label, icon?, at?, color?}]
type Item = { year: string; label: string; icon?: string; at?: string; color?: string };

export const Timeline = ({ items = [], at }: { items?: Item[]; at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const n = Math.max(1, items.length), top = 520, bot = 1200, step = (bot - top) / n, x = 250;
  const times = items.map((it, i) => at(it.at, 0.3 + i * 0.8));
  const last = Math.max(...times.map((v, i) => (t >= v ? i : -1)), -1);
  const grow = last < 0 ? 0 : top + step * (last + 0.5) + step * 0.5 * easeOut((t - times[last]) / 0.6);
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <line x1={x} y1={top} x2={x} y2={bot} stroke="rgba(255,255,255,0.15)" strokeWidth={10} strokeLinecap="round" />
      <line x1={x} y1={top} x2={x} y2={Math.max(top, grow)} stroke={C.saffron} strokeWidth={10} strokeLinecap="round" style={{ filter: `drop-shadow(0 0 12px ${C.saffron})` }} />
      {items.map((it, i) => {
        const s = spring({ frame: f - times[i] * fps, fps, config: { damping: 13, stiffness: 160 } });
        if (s <= 0.01) return null;
        const y = top + step * (i + 0.5), c = col(it.color, C.gold), current = i === last;
        return (
          <g key={i} opacity={Math.min(1, s * 1.4)} transform={`translate(${(1 - s) * 60} 0)`}>
            <circle cx={x} cy={y} r={current ? 30 : 22} fill="#0a1430" stroke={c} strokeWidth={8} />
            {it.icon && <text x={x - 150} y={y + 26} textAnchor="middle" fontSize={76}>{it.icon}</text>}
            <text x={x + 60} y={y - 6} fontFamily={BLACK} fontSize={current ? 84 : 66} fill={c}>{it.year}</text>
            <text x={x + 62} y={y + 50} fontFamily={XBOLD} fontSize={38} fill={C.white} opacity={0.92}>{it.label.toUpperCase()}</text>
          </g>
        );
      })}
    </svg>
  );
};
