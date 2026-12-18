import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col, easeOut } from "../theme";

// A process, step by step: 2-5 stages on a winding pipe, with particles that flow from one stage to
// the next and change colour as they go (dirty to clean, raw to cooked, rain to river...). Each stage
// lights up on its spoken word. For "first... then... then..." lines.
// stages: [{icon, label, at?, color?}]   from_color / to_color: particle colour at the start / end
// (theme names or #hex). particles: how many (default 26).
type Stage = { icon?: string; label: string; at?: string; color?: string };
export type FlowProps = { stages?: Stage[]; from_color?: string; to_color?: string; particles?: number };

const HEX: Record<string, string> = { saffron: "#ff9933", teal: "#40d6c8", white: "#ffffff", gold: "#ffd678", chili: "#f05446", leaf: "#82e178", sky: "#78beff", brown: "#8a5a32", grey: "#9aa0a8" };
const rgb = (c: string | undefined, d: string) => { const h = (c && (HEX[c.toLowerCase()] || (c.startsWith("#") ? c : ""))) || d; const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const mix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",")})`;

const TOP = 520, BOT = 1170;

export const Flow = ({ stages = [], from_color = "brown", to_color = "teal", particles = 26, at }: FlowProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const S = stages.slice(0, 5), n = Math.max(2, S.length);
  // zig-zag nodes: left, right, left...
  const pts = S.map((_, i) => ({ x: i % 2 ? 760 : 320, y: TOP + (BOT - TOP) * (n === 1 ? 0.5 : i / (n - 1)) }));
  const times = S.map((s, i) => at(s.at, 0.3 + i * 1.1));
  // path through the nodes with rounded turns
  let d = pts.length ? `M ${pts[0].x} ${pts[0].y}` : "";
  for (let i = 1; i < pts.length; i++) { const a = pts[i - 1], b = pts[i], my = (a.y + b.y) / 2; d += ` C ${a.x} ${my}, ${b.x} ${my}, ${b.x} ${b.y}`; }
  const segLen = (i: number) => Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y) * 1.15;
  const total = pts.slice(0, -1).reduce((s, _, i) => s + segLen(i), 0) || 1;
  // how far along the pipe the flow has reached: it reaches stage i at times[i]
  const reachAt = (time: number) => {
    if (time <= times[0]) return 0;
    for (let i = 1; i < times.length; i++) if (time < times[i]) {
      const before = pts.slice(0, i - 1).reduce((s, _, k) => s + segLen(k), 0);
      return (before + segLen(i - 1) * easeOut((time - times[i - 1]) / Math.max(0.3, times[i] - times[i - 1]))) / total;
    }
    return 1;
  };
  const reach = reachAt(t);
  const A = rgb(from_color, HEX.brown), B = rgb(to_color, HEX.teal);
  const pos = (u: number) => {                                    // point at fraction u of the pipe
    let s = u * total;
    for (let i = 0; i < pts.length - 1; i++) {
      const L = segLen(i); if (s <= L || i === pts.length - 2) {
        const k = clamp(s / L), a = pts[i], b = pts[i + 1], my = (a.y + b.y) / 2, q = 1 - k;
        const x = q * q * q * a.x + 3 * q * q * k * a.x + 3 * q * k * k * b.x + k * k * k * b.x;
        const y = q * q * q * a.y + 3 * q * q * k * my + 3 * q * k * k * my + k * k * k * b.y;
        return { x, y };
      }
      s -= L;
    }
    return pts[0];
  };
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <path d={d} stroke="rgba(255,255,255,0.12)" strokeWidth={46} fill="none" strokeLinecap="round" />
      <path d={d} stroke="rgba(120,190,255,0.25)" strokeWidth={30} fill="none" strokeLinecap="round" pathLength={1} strokeDasharray={`${reach} 1`} />
      {Array.from({ length: particles }).map((_, i) => {
        const u = ((t * 0.16 + i / particles) % 1);
        if (u > reach) return null;
        const p = pos(u), j = Math.sin(i * 12.9 + t * 3) * 7;
        return <circle key={i} cx={p.x + j} cy={p.y + Math.cos(i * 7.1 + t * 3) * 7} r={9 + (i % 3) * 3} fill={mix(A, B, u)} opacity={0.9} />;
      })}
      {S.map((s, i) => {
        const p = pts[i], k = spring({ frame: f - times[i] * fps, fps, config: { damping: 12, stiffness: 170 } });
        const lit = t >= times[i], c = col(s.color, C.saffron), right = p.x < 540;
        return (
          <g key={i}>
            <circle cx={p.x} cy={p.y} r={78} fill="#0a1430" stroke={lit ? c : "rgba(255,255,255,0.25)"} strokeWidth={8} style={lit ? { filter: `drop-shadow(0 0 16px ${c})` } : {}} />
            <text x={p.x} y={p.y + 28} textAnchor="middle" fontSize={78} opacity={lit ? 1 : 0.35}>{s.icon || "●"}</text>
            <g opacity={clamp(k * 1.3)} transform={`translate(${(1 - k) * (right ? 40 : -40)} 0)`}>
              <text x={right ? p.x + 110 : p.x - 110} y={p.y - 4} textAnchor={right ? "start" : "end"} fontFamily={XBOLD} fontSize={26} fill={c} letterSpacing={2}>{`STEP ${i + 1}`}</text>
              <text x={right ? p.x + 110 : p.x - 110} y={p.y + 40} textAnchor={right ? "start" : "end"} fontFamily={BLACK} fontSize={s.label.length > 11 ? 38 : 46} fill={C.white}>{s.label.toUpperCase()}</text>
            </g>
          </g>
        );
      })}
    </svg>
  );
};
