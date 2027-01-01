import React from "react";

// Role characters for studio dioramas (flat storybook cut-outs, drawn as SVG, no assets, no licences).
// Ported from blender3d/roles/flat2d/role2d.py. Local space 520x880, feet near y=812; RoleFigure scales it to ~150 units tall.
const OL = "#3a241c", SW = 5;
type Pose = "walk" | "talk" | "point" | "stand";
export type RoleDef = {
  skin: string; coat: string; sleeve: string; legs: string; shoes: string;
  headgear?: "pagri" | "crown" | "farmer_pagri" | "none"; hat?: string; band?: string; jewel?: string; beard?: string; mustache?: string;
  hair?: string; hairBack?: string; glasses?: boolean; stetho?: boolean; robe?: string; hem?: string; sash?: string; necklace?: string; coatOpen?: string;
  wig?: string; ermine?: string; gold?: string; velvet?: string; mantle?: { col: string; trim: string }; collar?: string; ribbon?: string;
  prop?: "sceptre" | "hoe" | "clipboard"; torsoW?: number; brow?: string;
};
export const ROLES: Record<string, RoleDef> = {
  mughal: { skin: "#c68a5e", headgear: "pagri", hat: "#f4ecd8", band: "#b01e2f", jewel: "#d1122b", beard: "#2b2018", mustache: "#2b2018", coat: "#f2ead8", robe: "#f2ead8", hem: "#e0b030", sleeve: "#f2ead8", sash: "#b01e2f", necklace: "#e0b030", shoes: "#7a3b1d", legs: "#f2ead8", coatOpen: "#e7d9b9" },
  british_king: { skin: "#f0c8a8", headgear: "crown", wig: "#eeeae2", ermine: "#fbf9f4", gold: "#e6b422", velvet: "#9a0f24", coat: "#c9a227", sleeve: "#c9a227", legs: "#f6f3ec", shoes: "#1a1410", mantle: { col: "#9a0f24", trim: "#fbf9f4" }, collar: "#fbf9f4", ribbon: "#1b4fa0", prop: "sceptre", brow: "#9d9a93" },
  farmer: { skin: "#a8693f", headgear: "farmer_pagri", hat: "#f3efe2", mustache: "#3b2a20", coat: "#efe9d8", sleeve: "#efe9d8", legs: "#f6f3e8", shoes: "#6b4a2a", prop: "hoe", torsoW: 60 },
  doctor: { skin: "#d9a47a", hair: "#1c1512", hairBack: "#1c1512", glasses: true, coat: "#f7f9fb", sleeve: "#f7f9fb", legs: "#2f5d73", shoes: "#2b2b2b", stetho: true, prop: "clipboard", coatOpen: "#3a8fa8" },
};
export const ROLE_NAMES = Object.keys(ROLES);

const P = (pts: number[][]) => pts.map((p) => p.join(",")).join(" ");
const limb = (key: string, piv: number[], ang: number, L: number, w: number, col: string, hand?: string) => {
  const a = (ang * Math.PI) / 180, e = [piv[0] + L * Math.sin(a), piv[1] + L * Math.cos(a)];
  return { e, el: <g key={key}><line x1={piv[0]} y1={piv[1]} x2={e[0]} y2={e[1]} stroke={OL} strokeWidth={w + SW * 2} strokeLinecap="round" /><line x1={piv[0]} y1={piv[1]} x2={e[0]} y2={e[1]} stroke={col} strokeWidth={w} strokeLinecap="round" />
    {hand && <circle cx={e[0]} cy={e[1]} r={w * 0.62} fill={hand} stroke={OL} strokeWidth={SW} />}</g> };
};

export const RoleFigure: React.FC<{ role: string; t: number; pose?: Pose }> = ({ role, t, pose = "walk" }) => {
  const R = ROLES[role] ?? ROLES.farmer, walk = pose === "walk";
  const p = (t * 2 * Math.PI) / 0.9, sw = walk ? Math.sin(p) : 0.12 * Math.sin(t * 1.7), bob = walk ? Math.abs(Math.sin(p)) * 7 : 2 * Math.sin(t * 2.2);
  const cx = 260, hip = [cx, 520 - bob], sh = [cx, 330 - bob], skin = R.skin, tw = R.torsoW ?? 66, hd = [cx + sw * 3, sh[1] - 82 - bob * 0.3];
  const st = { stroke: OL, strokeWidth: SW, strokeLinejoin: "round" as const };
  const o: React.ReactNode[] = [];
  if (R.mantle) { const m = R.mantle; o.push(<polygon key="m" points={P([[cx - 70, sh[1] - 5], [cx + 70, sh[1] - 5], [cx + 150 + sw * 6, 790], [cx - 150 + sw * 6, 790]])} fill={m.col} {...st} />, <polygon key="mt" points={P([[cx - 150 + sw * 6, 775], [cx + 150 + sw * 6, 775], [cx + 156 + sw * 6, 800], [cx - 156 + sw * 6, 800]])} fill={m.trim} {...st} />); }
  o.push(limb("ba", [sh[0] - 62, sh[1] + 10], -sw * 24 + 6, 150, 34, R.sleeve, skin).el);
  if (R.robe) {
    const z = sw * 7;
    o.push(<polygon key="rb" points={P([[cx - 62, hip[1] - 20], [cx + 62, hip[1] - 20], [cx + 112 + z, 800], [cx - 112 + z, 800]])} fill={R.robe} {...st} />,
      <polygon key="hm" points={P([[cx - 112 + z, 782], [cx + 112 + z, 782], [cx + 114 + z, 806], [cx - 114 + z, 806]])} fill={R.hem} {...st} />,
      <ellipse key="s1" cx={cx - 45 + Math.max(0, sw) * 30} cy={812} rx={32} ry={13} fill={R.shoes} {...st} />, <ellipse key="s2" cx={cx + 45 - Math.max(0, -sw) * 30} cy={812} rx={32} ry={13} fill={R.shoes} {...st} />);
  } else for (const [side, sg] of [[-1, 1], [1, -1]] as const) {
    const l = limb(`lg${side}`, [cx + side * 28, hip[1] - 5], sg * sw * 22, 255, 40, R.legs);
    o.push(l.el, <ellipse key={`sh${side}`} cx={l.e[0] + side * 4} cy={l.e[1] + 6} rx={34} ry={16} fill={R.shoes} {...st} />);
  }
  o.push(<polygon key="tor" points={P([[sh[0] - tw, sh[1] - 8], [sh[0] + tw, sh[1] - 8], [hip[0] + tw + 14, hip[1] + 10], [hip[0] - tw - 14, hip[1] + 10]])} fill={R.coat} {...st} />);
  if (R.coatOpen) o.push(<polygon key="co" points={P([[cx - 18, sh[1] - 8], [cx + 18, sh[1] - 8], [cx + 10, hip[1] + 10], [cx - 10, hip[1] + 10]])} fill={R.coatOpen} />);
  if (R.sash) o.push(<polygon key="sa" points={P([[hip[0] - tw - 16, hip[1] - 22], [hip[0] + tw + 16, hip[1] - 22], [hip[0] + tw + 16, hip[1] + 8], [hip[0] - tw - 16, hip[1] + 8]])} fill={R.sash} {...st} />, <polygon key="sat" points={P([[cx + 30, hip[1] + 5], [cx + 60, hip[1] + 70], [cx + 36, hip[1] + 72], [cx + 14, hip[1] + 8]])} fill={R.sash} {...st} />);
  if (R.ribbon) o.push(<polygon key="rib" points={P([[cx - tw + 6, sh[1] - 8], [cx - tw + 34, sh[1] - 8], [cx + tw - 2, hip[1] + 10], [cx + tw - 30, hip[1] + 10]])} fill={R.ribbon} />);
  if (R.collar) o.push(<ellipse key="col" cx={cx} cy={sh[1] - 6} rx={tw + 14} ry={30} fill={R.collar} {...st} />);
  if (R.necklace) for (let i = 0; i < 7; i++) o.push(<circle key={`n${i}`} cx={cx - 36 + i * 12} cy={sh[1] + 33 - Math.abs(i - 3) * 3} r={6} fill={R.necklace} />);
  if (R.stetho) o.push(<path key="stt" d={`M ${cx - 38} ${sh[1] + 22} Q ${cx} ${sh[1] + 120} ${cx + 38} ${sh[1] + 22}`} fill="none" stroke="#2b2b2b" strokeWidth={9} />, <circle key="stc" cx={cx + 18} cy={sh[1] + 86} r={13} fill="#9aa3aa" {...st} />);
  o.push(<rect key="nk" x={cx - 17} y={sh[1] - 40} width={34} height={35} rx={10} fill={skin} {...st} />);
  if (R.hairBack) o.push(<ellipse key="hb" cx={hd[0]} cy={hd[1] + 4} rx={82} ry={86} fill={R.hairBack} {...st} />, <rect key="hb1" x={hd[0] - 84} y={hd[1] - 10} width={36} height={114} rx={16} fill={R.hairBack} {...st} />, <rect key="hb2" x={hd[0] + 48} y={hd[1] - 10} width={36} height={114} rx={16} fill={R.hairBack} {...st} />);
  o.push(<ellipse key="ea1" cx={hd[0] - 71} cy={hd[1] + 6} rx={12} ry={19} fill={skin} {...st} />, <ellipse key="ea2" cx={hd[0] + 71} cy={hd[1] + 6} rx={12} ry={19} fill={skin} {...st} />, <ellipse key="hd" cx={hd[0]} cy={hd[1]} rx={70} ry={78} fill={skin} {...st} />);
  if (R.hair) o.push(<path key="hr" d={`M ${hd[0] - 74} ${hd[1] - 8} Q ${hd[0] - 70} ${hd[1] - 92} ${hd[0]} ${hd[1] - 92} Q ${hd[0] + 70} ${hd[1] - 92} ${hd[0] + 74} ${hd[1] - 8} L ${hd[0] + 60} ${hd[1] - 44} Q ${hd[0]} ${hd[1] - 62} ${hd[0] - 60} ${hd[1] - 44} Z`} fill={R.hair} {...st} />);
  const blink = t % 2.6 > 0.12 ? 1 : 0.15;
  for (const sx of [-1, 1]) o.push(<ellipse key={`ey${sx}`} cx={hd[0] + sx * 27} cy={hd[1] + 2} rx={8} ry={9 * blink} fill="#241612" />, <line key={`br${sx}`} x1={hd[0] + sx * 40} y1={hd[1] - 18} x2={hd[0] + sx * 16} y2={hd[1] - 23} stroke={R.brow ?? "#2a1a12"} strokeWidth={6} strokeLinecap="round" />);
  o.push(<ellipse key="no" cx={hd[0]} cy={hd[1] + 22} rx={9} ry={7} fill="#00000030" />);
  if (R.glasses) o.push(<g key="gl" fill="none" stroke="#222" strokeWidth={5}><ellipse cx={hd[0] - 27} cy={hd[1] + 3} rx={20} ry={17} /><ellipse cx={hd[0] + 27} cy={hd[1] + 3} rx={20} ry={17} /><line x1={hd[0] - 7} y1={hd[1]} x2={hd[0] + 7} y2={hd[1]} /></g>);
  if (R.beard) o.push(<polygon key="bd" points={P([[hd[0] - 54, hd[1] + 8], [hd[0] - 30, hd[1] + 50], [hd[0] + 30, hd[1] + 50], [hd[0] + 54, hd[1] + 8], [hd[0] + 48, hd[1] + 66], [hd[0], hd[1] + 104], [hd[0] - 48, hd[1] + 66]])} fill={R.beard} {...st} />, <ellipse key="bs" cx={hd[0]} cy={hd[1] + 28} rx={30} ry={24} fill={skin} />, <ellipse key="bm" cx={hd[0]} cy={hd[1] + 40} rx={15} ry={5} fill="#8a3b2b" />);
  else if (pose === "talk") o.push(<ellipse key="mo" cx={hd[0]} cy={hd[1] + 46} rx={13} ry={6 + 10 * Math.max(0, Math.sin(t * 11))} fill="#5a1d17" />);
  else o.push(<path key="mo" d={`M ${hd[0] - 18} ${hd[1] + 44} Q ${hd[0]} ${hd[1] + 62} ${hd[0] + 18} ${hd[1] + 44}`} fill="none" stroke="#7a2f24" strokeWidth={5} strokeLinecap="round" />);
  if (R.mustache) for (const sx of [-1, 1]) o.push(<ellipse key={`mu${sx}`} cx={hd[0] + sx * 20} cy={hd[1] + 34} rx={24} ry={8} fill={R.mustache} />);
  const g = R.headgear;
  if (g === "pagri") o.push(<g key="pg" {...st}><ellipse cx={hd[0]} cy={hd[1] - 84} rx={84} ry={40} fill={R.hat} /><rect x={hd[0] - 84} y={hd[1] - 98} width={168} height={46} rx={22} fill={R.hat} /><rect x={hd[0] - 86} y={hd[1] - 72} width={172} height={18} rx={9} fill={R.band} />
    <ellipse cx={hd[0] - 10} cy={hd[1] - 126} rx={64} ry={34} fill={R.hat} /><ellipse cx={hd[0] - 24} cy={hd[1] - 150} rx={36} ry={24} fill={R.hat} /><ellipse cx={hd[0]} cy={hd[1] - 66} rx={14} ry={16} fill={R.jewel} />
    {["#fff", "#2b2b2b", "#fff", "#2b2b2b"].map((c, i) => <line key={i} x1={hd[0] + 4 + i * 7} y1={hd[1] - 76} x2={hd[0] + 20 + i * 8 + sw * 2} y2={hd[1] - 170 - i * 6} stroke={c} strokeWidth={6} strokeLinecap="round" />)}</g>);
  if (g === "crown") o.push(<g key="cr" {...st}><ellipse cx={hd[0]} cy={hd[1] - 70} rx={78} ry={34} fill={R.wig} />
    {[-1, 1].map((sx) => [0, 1, 2].map((k) => <circle key={`${sx}${k}`} cx={hd[0] + sx * 82} cy={hd[1] - 30 + k * 30} r={17} fill={R.wig} />))}
    <rect x={hd[0] - 76} y={hd[1] - 98} width={152} height={26} rx={8} fill={R.ermine} />{[0, 1, 2, 3, 4, 5].map((i) => <ellipse key={i} cx={hd[0] - 60 + i * 24} cy={hd[1] - 85} rx={4} ry={5} fill="#1a1a1a" stroke="none" />)}
    <polygon points={P([[hd[0] - 68, hd[1] - 98], [hd[0] - 68, hd[1] - 128], [hd[0] - 42, hd[1] - 108], [hd[0] - 20, hd[1] - 136], [hd[0], hd[1] - 112], [hd[0] + 20, hd[1] - 136], [hd[0] + 42, hd[1] - 108], [hd[0] + 68, hd[1] - 128], [hd[0] + 68, hd[1] - 98]])} fill={R.gold} />
    <ellipse cx={hd[0]} cy={hd[1] - 122} rx={40} ry={22} fill={R.velvet} /><path d={`M ${hd[0] - 60} ${hd[1] - 100} A 60 52 0 0 1 ${hd[0] + 60} ${hd[1] - 100}`} fill="none" stroke={R.gold} strokeWidth={7} />
    <circle cx={hd[0]} cy={hd[1] - 168} r={8} fill={R.gold} /><rect x={hd[0] - 2} y={hd[1] - 188} width={4} height={22} fill={R.gold} /><rect x={hd[0] - 8} y={hd[1] - 181} width={16} height={4} fill={R.gold} /></g>);
  if (g === "farmer_pagri") o.push(<g key="fp" {...st}><ellipse cx={hd[0]} cy={hd[1] - 70} rx={80} ry={40} fill={R.hat} /><rect x={hd[0] - 80} y={hd[1] - 86} width={160} height={38} rx={18} fill={R.hat} /><ellipse cx={hd[0] + 30} cy={hd[1] - 98} rx={46} ry={28} fill={R.hat} />
    <line x1={hd[0] - 70} y1={hd[1] - 60} x2={hd[0] + 70} y2={hd[1] - 60} stroke="#d9d1be" strokeWidth={7} /><polygon points={P([[hd[0] + 60, hd[1] - 60], [hd[0] + 130, hd[1] - 20 + sw * 6], [hd[0] + 118, hd[1] - 2 + sw * 6], [hd[0] + 52, hd[1] - 48]])} fill={R.hat} /></g>);
  const fa = [sh[0] + 62, sh[1] + 10], arm = (a: number, L = 150) => limb("fa", fa, a, L, 34, R.sleeve, skin);
  if (pose === "talk") o.push(arm(62 + 12 * Math.sin(t * 6)).el);
  else if (pose === "point") o.push(arm(88, 155).el);
  else if (R.prop === "sceptre") { const a = arm(28 + sw * 5, 140), e = a.e; o.push(a.el, <line key="sc" x1={e[0] - 2} y1={e[1] + 70} x2={e[0] + 4} y2={e[1] - 200} stroke={R.gold} strokeWidth={9} strokeLinecap="round" />, <circle key="sco" cx={e[0] + 4} cy={e[1] - 212} r={18} fill={R.gold} {...st} />, <circle key="sci" cx={e[0] + 4} cy={e[1] - 212} r={8} fill={R.velvet} />); }
  else if (R.prop === "hoe") { const a = arm(26 + sw * 4, 138), e = a.e; o.push(a.el, <line key="ho" x1={e[0] - 20} y1={e[1] + 90} x2={e[0] + 22} y2={e[1] - 200} stroke="#6b4a2a" strokeWidth={9} strokeLinecap="round" />, <polygon key="hb" points={P([[e[0] + 18, e[1] - 200], [e[0] + 78, e[1] - 186], [e[0] + 62, e[1] - 158], [e[0] + 22, e[1] - 174]])} fill="#9aa0a6" {...st} />); }
  else if (R.prop === "clipboard") { const a = arm(-30, 120), e = a.e; o.push(a.el, <rect key="cb" x={e[0] - 8} y={e[1] - 70} width={70} height={106} rx={6} fill="#b88a54" {...st} />, <rect key="cp" x={e[0] - 2} y={e[1] - 60} width={58} height={88} rx={3} fill="#f5f2e8" />); }
  else o.push(arm(sw * 24 - 6).el);
  return <g transform="translate(-260 -812)">{o}</g>;
};
