import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp } from "../theme";

// A paper-cutout story scene for people and history: layered card silhouettes (far hills, a middle
// row of buildings/trees, people in front) with white paper edges and soft shadows. The layers slide
// at different speeds (a slow parallax dolly), so it feels filmed. For anecdotes: "local fishermen
// worked it out in the 1930s", "a king ordered...", "traders sailed in...".
// time: dawn | day | dusk | night        year: big tag, e.g. "1930s" (optional)
// backdrop: hills | city | sea | fields  (far layer)
// props: [{kind, x, scale?, at?}]  kind: hut | house | temple | fort | factory | tree | palm | boat | pond | tower | river
//   (river: a wide river across the scene; sewage: true makes it brown and murky; label)
// people: [{pose, x, scale?, flip?, at?, label?}]  pose: stand | walk | fish | carry | point | sit | crowd
// x is 0-100 across the screen. dolly: "left" | "right" | "in" (default "left").
type Prop = { kind: string; x: number; scale?: number; at?: string; sewage?: boolean; label?: string };
type Person = { pose?: string; x: number; scale?: number; flip?: boolean; at?: string; label?: string };
export type CutoutProps = { time?: string; year?: string; year_at?: string; backdrop?: string; props?: Prop[]; people?: Person[]; dolly?: string };

const SKY: Record<string, [string, string, string]> = {
  dawn: ["#2a3b6e", "#e9a07a", "#ffd27a"], day: ["#5fa8e8", "#bfe3ff", "#fff3c4"],
  dusk: ["#3a2350", "#d8665a", "#ffb35c"], night: ["#060b1e", "#18264d", "#dfe6ff"],
};
const PAPER = "#f6f0e1";
const H = 1920, GROUND = 1180;

const cut = (d: string, fill: string, k = 1) => (
  <g>
    <path d={d} fill="rgba(0,0,0,0.35)" transform={`translate(${6 * k} ${8 * k})`} />
    <path d={d} fill={fill} stroke={PAPER} strokeWidth={6 * k} strokeLinejoin="round" />
  </g>
);

const propPath = (kind: string, x: number, s: number): string => {
  const g = GROUND;
  switch (kind) {
    case "hut": return `M ${x - 70 * s} ${g} v ${-70 * s} l ${70 * s} ${-60 * s} l ${70 * s} ${60 * s} v ${70 * s} Z`;
    case "house": return `M ${x - 80 * s} ${g} v ${-110 * s} l ${80 * s} ${-60 * s} l ${80 * s} ${60 * s} v ${110 * s} Z`;
    case "temple": return `M ${x - 90 * s} ${g} v ${-80 * s} h ${30 * s} l ${60 * s} ${-170 * s} l ${60 * s} ${170 * s} h ${30 * s} v ${80 * s} Z`;
    case "fort": return `M ${x - 150 * s} ${g} v ${-140 * s} h ${30 * s} v ${-30 * s} h ${30 * s} v ${30 * s} h ${30 * s} v ${-30 * s} h ${30 * s} v ${30 * s} h ${30 * s} v ${-30 * s} h ${30 * s} v ${30 * s} h ${30 * s} v ${-30 * s} h ${30 * s} v ${30 * s} h ${30 * s} v ${140 * s} Z`;
    case "factory": return `M ${x - 130 * s} ${g} v ${-120 * s} l ${50 * s} ${-40 * s} v ${40 * s} l ${50 * s} ${-40 * s} v ${40 * s} l ${50 * s} ${-40 * s} v ${-80 * s} h ${30 * s} v ${200 * s} h ${30 * s} v ${120 * s} Z`;
    case "tree": return `M ${x - 10 * s} ${g} v ${-90 * s} c ${-90 * s} ${10 * s} ${-90 * s} ${-130 * s} ${10 * s} ${-150 * s} c ${100 * s} ${20 * s} ${100 * s} ${160 * s} ${10 * s} ${150 * s} v ${90 * s} Z`;
    case "palm": return `M ${x - 8 * s} ${g} q ${10 * s} ${-120 * s} ${20 * s} ${-230 * s} q ${-70 * s} ${-10 * s} ${-110 * s} ${30 * s} q ${50 * s} ${-60 * s} ${110 * s} ${-40 * s} q ${-20 * s} ${-60 * s} ${-80 * s} ${-70 * s} q ${70 * s} ${-10 * s} ${95 * s} ${55 * s} q ${40 * s} ${-55 * s} ${100 * s} ${-35 * s} q ${-60 * s} ${10 * s} ${-85 * s} ${55 * s} q ${70 * s} ${0} ${100 * s} ${50 * s} q ${-60 * s} ${-25 * s} ${-110 * s} ${-5 * s} q ${-10 * s} ${110 * s} ${-14 * s} ${200 * s} Z`;
    case "boat": return `M ${x - 120 * s} ${g - 50 * s} h ${240 * s} l ${-40 * s} ${50 * s} h ${-160 * s} Z M ${x - 4 * s} ${g - 50 * s} v ${-130 * s} l ${80 * s} ${110 * s} Z`;
    case "river": return `M -100 ${g - 40 * s} C 300 ${g - 70 * s}, 700 ${g - 20 * s}, 1180 ${g - 50 * s} V ${g + 70} H -100 Z`;
    case "pond": return `M ${x - 180 * s} ${g + 4} q ${180 * s} ${-50 * s} ${360 * s} 0 Z`;
    case "tower": return `M ${x - 40 * s} ${g} l ${25 * s} ${-300 * s} h ${30 * s} l ${25 * s} ${300 * s} Z`;
    default: return `M ${x - 60 * s} ${g} v ${-100 * s} h ${120 * s} v ${100 * s} Z`;
  }
};

// people: simple round-headed paper figures; `w` swings the limbs
const person = (pose: string, x: number, s: number, flip: boolean, w: number): string => {
  const f = flip ? -1 : 1, g = GROUND, hx = x, hy = g - 250 * s;
  const head = `M ${hx + 26 * s} ${hy} a ${26 * s} ${26 * s} 0 1 0 ${-52 * s} 0 a ${26 * s} ${26 * s} 0 1 0 ${52 * s} 0 Z`;
  const body = `M ${x - 30 * s} ${g - 215 * s} h ${60 * s} l ${8 * s} ${100 * s} h ${-76 * s} Z`;
  const legA = `M ${x - 24 * s} ${g - 118 * s} l ${(-18 + w * 22) * s} ${118 * s} h ${18 * s} l ${(10 + w * 6) * s} ${-110 * s} Z`;
  const legB = `M ${x + 24 * s} ${g - 118 * s} l ${(18 - w * 22) * s} ${118 * s} h ${-18 * s} l ${(-10 - w * 6) * s} ${-110 * s} Z`;
  const arm = (dx: number, dy: number) => `M ${x + f * 22 * s} ${g - 205 * s} l ${f * dx * s} ${dy * s} l ${f * 10 * s} ${6 * s} l ${-f * (dx - 4) * s} ${-dy * s} Z`;
  let extra = arm(30 + w * 18, 95);
  if (pose === "point") extra = arm(110, -30);
  if (pose === "fish") extra = arm(70, 30) + ` M ${x + f * 90 * s} ${g - 180 * s} l ${f * 170 * s} ${-120 * s} l ${f * 4 * s} ${6 * s} l ${-f * 170 * s} ${120 * s} Z`;
  if (pose === "carry") extra = arm(-20, -70) + ` M ${x - 60 * s} ${g - 330 * s} h ${120 * s} l ${-15 * s} ${45 * s} h ${-90 * s} Z`;
  if (pose === "sit") return head.replace(`${hy}`, `${hy + 90 * s}`) + ` M ${x - 30 * s} ${g - 125 * s} h ${60 * s} l ${6 * s} ${90 * s} h ${60 * s} v ${35 * s} h ${-130 * s} Z`;
  return head + " " + body + " " + legA + " " + legB + " " + extra;
};

export const Cutout = (p: CutoutProps & { at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps, durationInFrames } = useVideoConfig(); const t = f / fps;
  const [a, b, sun] = SKY[p.time || "day"] || SKY.day;
  const T = durationInFrames / fps, u = clamp(t / Math.max(1, T)), dir = p.dolly === "right" ? -1 : 1;
  const zoom = p.dolly === "in" ? 1 + 0.08 * u : 1.04;
  const pan = (depth: number) => (p.dolly === "in" ? 0 : dir * (-60 + 120 * u) * depth);
  const pop = (word: string | undefined, fb: number) => spring({ frame: f - p.at(word, fb) * fps, fps, config: { damping: 11, stiffness: 150 } });
  const far = p.backdrop || "hills";
  const farPath = far === "city"
    ? Array.from({ length: 14 }).map((_, i) => `M ${i * 90 - 60} ${GROUND - 90} v ${-(120 + ((i * 53) % 160))} h 70 v ${120 + ((i * 53) % 160)} Z`).join(" ")
    : far === "sea" ? `M -100 ${GROUND - 60} q 300 -40 600 0 t 600 0 V ${GROUND} H -100 Z`
    : far === "fields" ? `M -100 ${GROUND - 80} q 400 -60 800 -10 t 600 0 V ${GROUND} H -100 Z`
    : `M -100 ${GROUND - 80} q 200 -260 420 -120 q 160 -200 380 -40 q 170 -150 420 30 V ${GROUND} H -100 Z`;
  const yr = p.year ? spring({ frame: f - p.at(p.year_at, 0.2) * fps, fps, config: { damping: 12 } }) : 0;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="cutsky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.25" stopColor={a} /><stop offset="0.62" stopColor={b} />
        </linearGradient>
        <filter id="grain"><feTurbulence baseFrequency="0.9" numOctaves="2" seed={Math.floor(t * 12)} /><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .06 0" /></filter>
      </defs>
      <g transform={`translate(540 ${H / 2}) scale(${zoom}) translate(-540 ${-H / 2})`}>
        <rect x={-100} y={430} width={1280} height={GROUND - 430 + 10} fill="url(#cutsky)" />
        <g transform={`translate(${pan(0.15)} 0)`}>{cut(`M ${760 + 0} ${620} a 70 70 0 1 0 0.1 0 Z`, sun, 0.6)}</g>
        <g transform={`translate(${pan(0.35)} 0)`}>{cut(farPath, p.time === "night" ? "#1d2a4a" : "#6d7c8c", 0.7)}</g>
        <g transform={`translate(${pan(0.65)} 0)`}>
          {(p.props || []).map((q, i) => { const k = pop(q.at, 0.1 + i * 0.25); if (k <= 0.01 || q.kind === "river") return null;
            const x = 10.8 * q.x, s = (q.scale || 1);
            return <g key={i} transform={`translate(0 ${(1 - clamp(k)) * 160})`} opacity={clamp(k * 2)}>{cut(propPath(q.kind, x, s), q.kind === "pond" ? "#3f8fc4" : q.kind === "river" ? (q.sewage ? "#6e5a2e" : "#3f8fc4") : p.time === "night" ? "#2b3652" : "#4a5a6a")}
              {q.kind === "river" && Array.from({ length: 9 }).map((_, j) => { const xx = ((j * 140 + t * 90) % 1300) - 110; return <path key={j} d={`M ${xx} ${GROUND - 24 * s} q 30 -10 60 0`} stroke={q.sewage ? "#a8925a" : "rgba(255,255,255,.6)"} strokeWidth={5} fill="none" />; })}
              {q.kind === "river" && q.label && <text x={540} y={GROUND - 70 * s} textAnchor="middle" fontFamily={BLACK} fontSize={40} fill={PAPER} stroke="#14161c" strokeWidth={6} paintOrder="stroke">{q.label.toUpperCase()}</text>}</g>; })}
        </g>
        <rect x={-100} y={GROUND} width={1280} height={60} fill={p.time === "night" ? "#141c33" : "#3b4a3a"} />
        {(p.props || []).filter((q) => q.kind === "river").map((q, i) => { const k = pop(q.at, 0.1); if (k <= 0.01) return null; const s = q.scale || 1;
          return <g key={"rv" + i} opacity={clamp(k * 2)}>{cut(propPath("river", 0, s), q.sewage ? "#6e5a2e" : "#3f8fc4")}
            {Array.from({ length: 10 }).map((_, j) => { const xx = ((j * 130 + t * 90) % 1300) - 110; return <path key={j} d={`M ${xx} ${GROUND + 10 + (j % 3) * 18} q 30 -10 60 0`} stroke={q.sewage ? "#a8925a" : "rgba(255,255,255,.6)"} strokeWidth={5} fill="none" />; })}
            {q.label && <text x={540} y={GROUND + 52} textAnchor="middle" fontFamily={BLACK} fontSize={38} fill={PAPER} stroke="#14161c" strokeWidth={6} paintOrder="stroke">{q.label.toUpperCase()}</text>}</g>; })}
        <g transform={`translate(${pan(1)} 0)`}>
          {(p.people || []).map((q, i) => { const k = pop(q.at, 0.4 + i * 0.3); if (k <= 0.01) return null;
            const walk = q.pose === "walk" ? Math.sin(t * 6 + i) : 0, x = 10.8 * q.x + (q.pose === "walk" ? (q.flip ? -1 : 1) * 30 * t : 0), s = q.scale || 1;
            const d = q.pose === "crowd" ? [-70, 0, 70].map((o, j) => person("stand", x + o * s, s * (j === 1 ? 1 : 0.88), j === 2, 0)).join(" ") : person(q.pose || "stand", x, s, !!q.flip, walk);
            return <g key={i} transform={`translate(0 ${(1 - clamp(k)) * 120})`} opacity={clamp(k * 2)}>
              {cut(d, "#14161c")}
              {q.label && <text x={x} y={GROUND + 50} textAnchor="middle" fontFamily={XBOLD} fontSize={30} fill={C.white}>{q.label.toUpperCase()}</text>}
            </g>; })}
        </g>
        <rect x={-100} y={420} width={1280} height={GROUND - 420 + 70} filter="url(#grain)" />
      </g>
      {p.year && <g transform={`translate(${540} ${560}) rotate(-4) scale(${0.7 + 0.3 * yr})`} opacity={clamp(yr * 1.5)}>
        <rect x={-190} y={-70} width={380} height={110} fill={PAPER} />
        <text x={0} y={18} textAnchor="middle" fontFamily={BLACK} fontSize={80} fill="#14161c">{p.year.toUpperCase()}</text>
      </g>}
    </svg>
  );
};
