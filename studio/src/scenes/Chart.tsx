import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col, easeOut } from "../theme";

// Numbers that move. Two looks:
//  "bars":  2-5 horizontal bars that grow on their words, each value counting up beside it.
//           items: [{label, value, display?, icon?, color?, at?}]  (display = text shown at the end, e.g. "75 CR")
//  "count": one big number counting up over a rising line, with a short label under it.
//           value, prefix?, suffix?, label, display? (final text, e.g. "10,500"), at?
// Only numbers from the script and its sources.
type Bar = { label: string; value: number; display?: string; icon?: string; color?: string; at?: string };
export type ChartProps = { type?: string; items?: Bar[]; value?: number; prefix?: string; suffix?: string; label?: string; display?: string; count_at?: string };

const fmt = (v: number, final: number) => {
  const d = final % 1 !== 0 ? 1 : 0, s = v.toFixed(d);
  const [a, b] = s.split("."), x = a.replace(/\B(?=(\d{2})*(\d{3})(?!\d))/g, ","); // Indian grouping
  return b ? `${x}.${b}` : x;
};

const Bars = ({ items, at }: { items: Bar[]; at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const B = items.slice(0, 5), max = Math.max(...B.map((b) => b.value), 1), top = 540, rowH = Math.min(150, 640 / Math.max(1, B.length));
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      {B.map((b, i) => {
        const t0 = at(b.at, 0.3 + i * 0.6), g = easeOut((t - t0) / 1.2), k = spring({ frame: f - t0 * fps, fps, config: { damping: 14 } });
        const y = top + i * rowH, w = 820 * (b.value / max) * g, c = col(b.color, [C.saffron, C.teal, C.gold, C.sky, C.leaf][i % 5]);
        if (k <= 0.01) return null;
        return (
          <g key={i} opacity={clamp(k * 1.4)}>
            <text x={130} y={y + 4} fontFamily={XBOLD} fontSize={32} fill={C.white} opacity={0.9}>{(b.icon ? b.icon + " " : "") + b.label.toUpperCase()}</text>
            <rect x={130} y={y + 22} width={820} height={rowH * 0.42} rx={rowH * 0.12} fill="rgba(255,255,255,0.08)" />
            <rect x={130} y={y + 22} width={Math.max(4, w)} height={rowH * 0.42} rx={rowH * 0.12} fill={c} style={{ filter: `drop-shadow(0 0 12px ${c})` }} />
            <text x={Math.min(950, 130 + w + 16)} y={y + 22 + rowH * 0.32} textAnchor={130 + w + 16 > 760 ? "end" : "start"} dx={130 + w + 16 > 760 ? -30 : 0}
              fontFamily={BLACK} fontSize={rowH * 0.3} fill={130 + w + 16 > 760 ? "#0a1430" : C.white}>{g >= 1 && b.display ? b.display.toUpperCase() : fmt(b.value * g, b.value)}</text>
          </g>
        );
      })}
    </svg>
  );
};

const Count = (p: ChartProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const t0 = p.at(p.count_at, 0.3), g = easeOut((t - t0) / 1.8), v = (p.value || 0) * g;
  const N = 40, pts = Array.from({ length: N + 1 }, (_, i) => { const u = i / N, y = Math.pow(u, 2.2) + 0.04 * Math.sin(u * 19); return [120 + u * 840, 1150 - 380 * y]; });
  const shown = Math.max(1, Math.round(N * g)), line = pts.slice(0, shown + 1).map((q) => q.join(",")).join(" "), tip = pts[shown];
  const k = spring({ frame: f - t0 * fps, fps, config: { damping: 12, stiffness: 150 } });
  const text = g >= 1 && p.display ? p.display : fmt(v, p.value || 0);
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <polyline points={`120,1150 ${line} ${tip[0]},1150`} fill="rgba(255,153,51,0.13)" stroke="none" />
      <polyline points={line} fill="none" stroke={C.saffron} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" style={{ filter: `drop-shadow(0 0 14px ${C.saffron})` }} />
      <circle cx={tip[0]} cy={tip[1]} r={16} fill={C.white} />
      <line x1={120} y1={1150} x2={960} y2={1150} stroke="rgba(255,255,255,0.25)" strokeWidth={4} />
      <g transform={`translate(540 ${600}) scale(${0.8 + 0.2 * k})`} opacity={clamp(k * 1.3)}>
        <text x={0} y={0} textAnchor="middle" fontFamily={BLACK} fontSize={text.length > 8 ? 130 : 160} fill={C.gold} style={{ filter: "drop-shadow(0 6px 18px rgba(0,0,0,.6))" }}>{(p.prefix || "") + text + (p.suffix || "")}</text>
        {p.label && <text x={0} y={70} textAnchor="middle" fontFamily={XBOLD} fontSize={40} fill={C.white} opacity={0.92}>{p.label.toUpperCase()}</text>}
      </g>
    </svg>
  );
};

// "picto": the thing itself, counted: each row is a big number + a row of icons of WHAT is counted
// (fish, vegetables, trucks...) popping in one by one. items: [{icon, display, label, n?, at?, color?}]
const Picto = ({ items, at }: { items: (Bar & { n?: number })[]; at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const B = items.slice(0, 3), rowH = Math.min(260, 700 / Math.max(1, B.length)), top = 500;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      {B.map((b, i) => {
        const t0 = at(b.at, 0.3 + i * 0.9), y = top + i * rowH, n = Math.max(1, Math.min(10, b.n || 8)), c = col(b.color, [C.gold, C.leaf, C.sky][i % 3]);
        const k = spring({ frame: f - t0 * fps, fps, config: { damping: 13 } });
        if (k <= 0.01) return null;
        const sz = Math.min(n <= 3 ? (B.length > 1 ? 120 : 190) : 92, 900 / n), x0 = 540 - (n * sz) / 2;  // few icons: big and centred, never a small strip on the left
        return (
          <g key={i} opacity={clamp(k * 1.4)}>
            <text x={540} textAnchor="middle" y={y + 70} fontFamily={BLACK} fontSize={84} fill={c} style={{ filter: "drop-shadow(0 4px 12px rgba(0,0,0,.6))" }}>{(b.display || String(b.value)).toUpperCase()}</text>
            <text x={540} textAnchor="middle" y={y + 112} fontFamily={XBOLD} fontSize={34} fill={C.white} opacity={0.92}>{b.label.toUpperCase()}</text>
            {Array.from({ length: n }).map((_, j) => {
              const s = spring({ frame: f - (t0 + 0.25 + j * 0.07) * fps, fps, config: { damping: 10, stiffness: 200 } });
              return s > 0.01 ? <text key={j} x={x0 + j * sz + sz / 2} y={y + 120 + sz * 1.05} textAnchor="middle" fontSize={sz * s}>{b.icon || "●"}</text> : null;
            })}
          </g>
        );
      })}
    </svg>
  );
};

export const Chart = (p: ChartProps & { at: (w?: string, fb?: number) => number }) =>
  p.type === "count" ? <Count {...p} /> : p.type === "picto" ? <Picto items={(p.items || []) as any} at={p.at} /> : <Bars items={p.items || []} at={p.at} />;
