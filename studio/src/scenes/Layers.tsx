import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col, easeOut } from "../theme";

// Flat "exploded view": an object drawn as a stack of 2.5D slabs that lifts apart layer by layer,
// each layer with a leader line and a label. For "what's inside" lines: the layers of a banknote,
// a road, a pond, the ground under a stepwell, a dam wall, the atmosphere.
// layers: top first, 2-6 of {name, note?, color?, look?, at?}
//   look: plain | water | soil | rock | grid | dots | glow | leaf
// shape: "slab" (default, a rectangle seen at an angle) or "disc" (a round object, e.g. a coin or a pond)
// explode_at: the word on which the stack comes apart (default 0.6 s in); each label pops on its own `at`.
type Layer = { name: string; note?: string; color?: string; look?: string; at?: string };
export type LayersProps = { layers?: Layer[]; shape?: string; explode_at?: string; title?: string };

const HEX: Record<string, string> = {
  saffron: "#ff9933", teal: "#40d6c8", white: "#f2f2f2", gold: "#ffd678", chili: "#f05446", leaf: "#82e178", sky: "#78beff",
  water: "#2f8fe0", soil: "#8a5a32", rock: "#7a7f8c", grey: "#9aa0a8", dark: "#2a3142", paper: "#efe6cf", green: "#3fa34d",
};
const hex = (c?: string, d = "#78beff") => (c && (HEX[c.toLowerCase()] || (c.startsWith("#") ? c : ""))) || d;
const shade = (h: string, k: number) => {
  const n = parseInt(h.slice(1), 16), r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  const f = (v: number) => Math.round(clamp(k > 1 ? v + (255 - v) * (k - 1) : v * k, 0, 255));
  return `rgb(${f(r)},${f(g)},${f(b)})`;
};
const rnd = (i: number) => { const v = Math.sin(i * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

const CX = 330, HW = 250, HD = 95;      // centre x of the stack, half width, half depth (in screen px)

const Texture = ({ look, id, color, t }: { look: string; id: string; color: string; t: number }) => {
  // drawn inside a clipPath of the slab's top face (local coordinates around 0,0)
  const items: React.ReactNode[] = [];
  if (look === "water") for (let i = 0; i < 6; i++) {
    const y = -HD + 25 + i * 28, o = Math.sin(t * 2 + i) * 14;
    items.push(<path key={i} d={`M ${-HW + 30 + o} ${y} q 30 -10 60 0 t 60 0 t 60 0`} stroke="rgba(255,255,255,0.55)" strokeWidth={4} fill="none" />);
  }
  if (look === "soil" || look === "rock" || look === "dots") for (let i = 0; i < 46; i++) {
    const x = -HW + rnd(i) * HW * 2, y = -HD + rnd(i + 99) * HD * 2, r = look === "rock" ? 8 + rnd(i + 7) * 16 : 4 + rnd(i + 3) * 6;
    items.push(<ellipse key={i} cx={x} cy={y} rx={r} ry={r * 0.55} fill={shade(color, look === "dots" ? 1.5 : 0.7)} opacity={0.8} />);
  }
  if (look === "grid") for (let i = -6; i <= 6; i++) {
    items.push(<line key={"a" + i} x1={i * 40 - 120} y1={-HD} x2={i * 40 + 120} y2={HD} stroke={shade(color, 0.55)} strokeWidth={5} />);
    items.push(<line key={"b" + i} x1={i * 40 + 120} y1={-HD} x2={i * 40 - 120} y2={HD} stroke={shade(color, 0.55)} strokeWidth={5} />);
  }
  if (look === "leaf") for (let i = 0; i < 22; i++) {
    const x = -HW + 20 + rnd(i) * (HW * 2 - 40), y = -HD + 15 + rnd(i + 50) * (HD * 2 - 30), a = rnd(i + 5) * 180;
    items.push(<ellipse key={i} cx={x} cy={y} rx={16} ry={6} fill={shade(color, 1.35)} transform={`rotate(${a} ${x} ${y})`} />);
  }
  if (look === "glow") items.push(<ellipse key="g" cx={0} cy={0} rx={HW * 0.8} ry={HD * 0.7} fill={shade(color, 1.6)} opacity={0.35 + 0.15 * Math.sin(t * 3)} />);
  return <g clipPath={`url(#${id})`}>{items}</g>;
};

export const Layers = ({ layers = [], shape = "slab", explode_at, at }: LayersProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const L = layers.slice(0, 6), n = Math.max(1, L.length);
  const t0 = at(explode_at, 0.6), e = easeOut((t - t0) / 1.3);
  const thick = n > 4 ? 34 : 44, gap0 = thick, gap1 = Math.min(150, (720 - thick) / Math.max(1, n - 1));
  const baseY = 1130 - thick;                       // top face centre of the bottom layer when stacked
  const yOf = (i: number) => {                       // i = 0 top layer
    const k = n - 1 - i, d = easeOut((t - t0 - (n - 1 - k) * 0.08) / 1.2);
    return baseY - k * (gap0 + (gap1 - gap0) * d) - 40 * Math.sin(Math.min(1, d) * Math.PI) * 0;
  };
  const sway = Math.sin(t * 0.9) * 10;
  const face = (y: number) => shape === "disc"
    ? `M ${CX - HW} ${y} a ${HW} ${HD} 0 1 0 ${HW * 2} 0 a ${HW} ${HD} 0 1 0 ${-HW * 2} 0 Z`
    : `M ${CX} ${y - HD} L ${CX + HW} ${y} L ${CX} ${y + HD} L ${CX - HW} ${y} Z`;
  const side = (y: number) => shape === "disc"
    ? `M ${CX - HW} ${y} a ${HW} ${HD} 0 0 0 ${HW * 2} 0 L ${CX + HW} ${y + thick} a ${HW} ${HD} 0 0 1 ${-HW * 2} 0 Z`
    : `M ${CX - HW} ${y} L ${CX} ${y + HD} L ${CX} ${y + HD + thick} L ${CX - HW} ${y + thick} Z`;
  const side2 = (y: number) => shape === "disc" ? "" : `M ${CX} ${y + HD} L ${CX + HW} ${y} L ${CX + HW} ${y + thick} L ${CX} ${y + HD + thick} Z`;
  const labelX = 650, ys = L.map((_, i) => yOf(i));
  // label rows: follow their layer but keep at least 120 px apart
  const ly: number[] = []; ys.forEach((y, i) => { ly[i] = Math.max(y - 10, i ? ly[i - 1] + 120 : 470); });
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs>
        {L.map((_, i) => <clipPath key={i} id={`lf${i}`}><path d={face(0).replace(/M \S+ \S+/, (m) => m)} transform={`translate(${-CX} 0)`} /></clipPath>)}
      </defs>
      <g transform={`translate(${sway} 0)`}>
        <ellipse cx={CX} cy={baseY + thick + HD + 30} rx={HW * 1.1} ry={HD * 0.6} fill="rgba(0,0,0,0.35)" />
        {L.map((_, j) => {
          const i = n - 1 - j, ly0 = ys[i], c = hex(L[i].color, ["#78beff", "#40d6c8", "#ffd678", "#ff9933", "#8a5a32", "#7a7f8c"][i % 6]);
          const look = L[i].look || "plain";
          const op = look === "water" ? 0.88 : 1;
          return (
            <g key={i} opacity={op}>
              <path d={side(ly0)} fill={shade(c, 0.62)} />
              {side2(ly0) && <path d={side2(ly0)} fill={shade(c, 0.45)} />}
              <path d={face(ly0)} fill={c} stroke={shade(c, 1.35)} strokeWidth={3} />
              <g transform={`translate(${CX} ${ly0})`}><Texture look={look} id={`lf${i}`} color={c} t={t} /></g>
            </g>
          );
        })}
      </g>
      {L.map((l, i) => {
        const la = clamp((t - Math.max(t0 + 0.5 + i * 0.15, at(l.at, -1))) / 0.35);
        if (la <= 0 || e < 0.3) return null;
        const ax = CX + sway + (shape === "disc" ? HW * 0.75 : HW * 0.55), ay = ys[i] + (shape === "disc" ? HD * 0.3 : HD * 0.45);
        const c = col(l.color && C[l.color] ? l.color : undefined, C.gold);
        return (
          <g key={"l" + i} opacity={la}>
            <polyline points={`${ax},${ay} ${labelX - 50},${ly[i]} ${labelX - 10},${ly[i]}`} fill="none" stroke="rgba(255,255,255,0.75)" strokeWidth={3} />
            <circle cx={ax} cy={ay} r={9} fill={C.saffron} />
            <text x={labelX} y={ly[i] - 4} fontFamily={XBOLD} fontSize={22} fill={C.saffron} letterSpacing={2}>{String(i + 1).padStart(2, "0")}</text>
            <text x={labelX} y={ly[i] + 36} fontFamily={BLACK} fontSize={l.name.length > 12 ? 34 : 40} fill={c === C.gold ? C.white : c}>{l.name.toUpperCase()}</text>
            {l.note && <text x={labelX} y={ly[i] + 74} fontFamily={XBOLD} fontSize={26} fill="rgba(255,255,255,0.72)">{l.note.toUpperCase()}</text>}
          </g>
        );
      })}
    </svg>
  );
};
