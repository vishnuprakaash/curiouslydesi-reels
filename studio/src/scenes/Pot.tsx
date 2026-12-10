import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, BOLD, C, XBOLD, clamp, easeOut, shadow } from "../theme";

// A pot (or pressure cooker) on a flame, with optional air arrows pressing down, steam pushing up,
// trapped steam under a locked lid, a thermometer and a bowl of dal. Everything is drawn, no emoji.
type P = {
  air?: number; steam?: number; bubbles?: number; flame?: boolean; cooker?: boolean; trapped?: boolean;
  thermo?: number; thermoFrom?: number; bowl?: string; stamp?: string; airLabel?: string; steamLabel?: string;
};

const rnd = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

const Arrow = ({ x, y1, y2, w, color, o }: { x: number; y1: number; y2: number; w: number; color: string; o: number }) => {
  const dir = Math.sign(y2 - y1), head = 26 + w * 1.6;
  return (
    <g opacity={o} style={{ filter: `drop-shadow(0 0 10px ${color})` }}>
      <line x1={x} y1={y1} x2={x} y2={y2 - dir * head * 0.8} stroke={color} strokeWidth={w} strokeLinecap="round" />
      <polygon points={`${x},${y2} ${x - head * 0.75},${y2 - dir * head} ${x + head * 0.75},${y2 - dir * head}`} fill={color} />
    </g>
  );
};

export const Pot = (p: P) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const pop = (d: number) => spring({ frame: f - d * fps, fps, config: { damping: 13, stiffness: 150 } });
  const cooker = !!p.cooker;
  const rimY = cooker ? 770 : 800, waterY = cooker ? 910 : 860, botY = 1110, xl = 330, xr = 750;
  const body = `M ${xl} ${rimY} L ${xr} ${rimY} L ${xr - 18} ${botY - 30} Q ${xr - 22} ${botY} ${xr - 60} ${botY} L ${xl + 60} ${botY} Q ${xl + 22} ${botY} ${xl + 18} ${botY - 30} Z`;
  const sIn = pop(0);
  const wave = (k: number) => {
    let d = `M ${xl + 14} ${waterY}`;
    for (let x = xl + 14; x <= xr - 14; x += 20) d += ` L ${x} ${waterY + Math.sin(x / 38 + t * (p.bubbles ? 9 : 2) + k) * (p.bubbles ? 7 : 3)}`;
    return d + ` L ${xr - 18} ${botY - 30} Q ${xr - 22} ${botY - 8} ${xr - 60} ${botY - 8} L ${xl + 60} ${botY - 8} Q ${xl + 22} ${botY - 8} ${xl + 18} ${botY - 30} Z`;
  };
  // air arrows (outside, from above) or trapped-steam arrows (inside, under the lid)
  const airN = 5, airW = 8 + 8 * (p.air ?? 0);
  const airO = (p.air ?? 0) > 0 ? easeOut((t - 0.25) / 0.4) : 0;
  const bob = Math.sin(t * 5) * 8;
  const thermoT = p.thermo != null ? interpolate(t, [0.5, 2.2], [p.thermoFrom ?? 25, p.thermo], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const tubeTop = 640, tubeBot = 1040, tH = (v: number) => tubeBot - (tubeBot - tubeTop) * clamp(v / 130);
  const stampS = p.stamp ? spring({ frame: f - 0.35 * fps, fps, config: { damping: 10, stiffness: 220 } }) : 0;
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      <defs>
        <linearGradient id="steel" x1="0" x2="1"><stop offset="0" stopColor="#5d6a80" /><stop offset="0.35" stopColor="#c9d3e0" /><stop offset="0.6" stopColor="#8e9bb0" /><stop offset="1" stopColor="#4a5568" /></linearGradient>
        <linearGradient id="water" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="rgba(120,200,255,0.95)" /><stop offset="1" stopColor="rgba(40,110,220,0.95)" /></linearGradient>
        <linearGradient id="lid" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3a4254" /><stop offset="1" stopColor="#1c2230" /></linearGradient>
        <radialGradient id="flame" cx="0.5" cy="0.8" r="0.7"><stop offset="0" stopColor="#fff3b0" /><stop offset="0.45" stopColor="#ffb020" /><stop offset="1" stopColor="rgba(255,80,20,0)" /></radialGradient>
        <clipPath id="inside"><path d={body} /></clipPath>
      </defs>
      <g transform={`translate(540 ${960}) scale(${0.9 + 0.1 * sIn}) translate(-540 -960)`} opacity={sIn}>
        {/* stove + flame */}
        <rect x={300} y={botY + 6} width={480} height={18} rx={9} fill="#2b3346" />
        {p.flame && Array.from({ length: 7 }).map((_, i) => {
          const x = 380 + i * 53, h = 70 + 22 * Math.sin(t * 13 + i * 1.7) + 10 * Math.sin(t * 29 + i);
          return <ellipse key={i} cx={x} cy={botY + 30 - h / 2} rx={22} ry={h / 2} fill="url(#flame)" opacity={0.95} />;
        })}
        {/* handles */}
        <rect x={xl - 70} y={rimY + 40} width={80} height={22} rx={11} fill="#2b3346" />
        <rect x={xr - 10} y={rimY + 40} width={cooker ? 210 : 80} height={22} rx={11} fill="#2b3346" />
        {/* body + water */}
        <path d={body} fill="url(#steel)" stroke="rgba(255,255,255,0.35)" strokeWidth={3} />
        <g clipPath="url(#inside)">
          <path d={wave(0)} fill="url(#water)" />
          {Array.from({ length: Math.round(14 * (p.bubbles ?? 0)) }).map((_, i) => {
            const sp = 0.6 + rnd(i) * 0.7, ph = (t * sp + rnd(i + 9)) % 1;
            const y = botY - 20 - ph * (botY - 20 - waterY), x = xl + 50 + rnd(i + 3) * (xr - xl - 100) + Math.sin(t * 6 + i) * 6;
            return <circle key={i} cx={x} cy={y} r={7 + rnd(i + 5) * 12} fill="rgba(255,255,255,0.18)" stroke="rgba(255,255,255,0.75)" strokeWidth={3} />;
          })}
          {/* trapped steam swirls under the cooker lid */}
          {p.trapped && Array.from({ length: 9 }).map((_, i) => {
            const x = xl + 40 + ((i * 47 + t * 90 * (i % 2 ? 1 : -1)) % (xr - xl - 80) + (xr - xl - 80)) % (xr - xl - 80);
            return <ellipse key={i} cx={x} cy={rimY + 40 + (i % 3) * 30} rx={44} ry={16} fill="rgba(235,245,255,0.35)" opacity={easeOut((t - 0.3) / 0.6)} />;
          })}
        </g>
        {/* cooker lid + whistle */}
        {cooker && (
          <g>
            <path d={`M ${xl - 14} ${rimY + 6} Q 540 ${rimY - 70} ${xr + 14} ${rimY + 6} Z`} fill="url(#lid)" stroke="rgba(255,255,255,0.3)" strokeWidth={3} />
            <rect x={522} y={rimY - 92} width={36} height={52} rx={8} fill="#1c2230" stroke="rgba(255,255,255,0.35)" strokeWidth={3}
              transform={`rotate(${p.trapped ? Math.sin(t * 20) * 4 : 0} 540 ${rimY - 40})`} />
          </g>
        )}
        {/* air pressing down from above (open pot) */}
        {!cooker && airO > 0 && Array.from({ length: airN }).map((_, i) => {
          const x = 380 + i * 80;
          return <Arrow key={i} x={x} y1={520 + bob} y2={waterY - 30 + bob * 0.4} w={airW} color={C.teal} o={airO} />;
        })}
        {!cooker && airO > 0 && <text x={540} y={490} textAnchor="middle" fontFamily={XBOLD} fontSize={38} fill={C.teal} opacity={airO}>{p.airLabel || "AIR PRESSES DOWN"}</text>}
        {/* trapped steam pressing down inside the cooker */}
        {p.trapped && Array.from({ length: 4 }).map((_, i) => (
          <Arrow key={i} x={400 + i * 93} y1={rimY + 20} y2={waterY - 8} w={14} color={C.gold} o={easeOut((t - 0.6) / 0.4)} />
        ))}
        {p.trapped && <text x={540} y={rimY - 120} textAnchor="middle" fontFamily={XBOLD} fontSize={38} fill={C.gold} opacity={easeOut((t - 0.6) / 0.4)}>STEAM TRAPPED = HEAVY LID</text>}
        {/* steam pushing up (open pot) */}
        {(p.steam ?? 0) > 0 && !cooker && Array.from({ length: 4 }).map((_, i) => {
          const o = easeOut((t - 0.9) / 0.4), x = 420 + i * 80, lift = Math.sin(t * 5 + 1.6) * 8;
          return <Arrow key={i} x={x} y1={waterY - 10} y2={640 - lift} w={10} color={C.saffron} o={o} />;
        })}
        {(p.steam ?? 0) > 0 && !cooker && <text x={540} y={1180 + 30} textAnchor="middle" fontFamily={XBOLD} fontSize={36} fill={C.saffron} opacity={easeOut((t - 0.9) / 0.4)}>{p.steamLabel || "STEAM PUSHES BACK"}</text>}
      </g>
      {/* thermometer */}
      {p.thermo != null && (
        <g opacity={easeOut((t - 0.3) / 0.4)}>
          <rect x={905} y={tubeTop - 20} width={50} height={tubeBot - tubeTop + 40} rx={25} fill="rgba(255,255,255,0.12)" stroke="rgba(255,255,255,0.6)" strokeWidth={4} />
          <circle cx={930} cy={tubeBot + 40} r={42} fill={C.chili} stroke="rgba(255,255,255,0.6)" strokeWidth={4} />
          <rect x={918} y={tH(thermoT)} width={24} height={tubeBot + 20 - tH(thermoT)} rx={12} fill={C.chili} />
          {[100, 120].map((v) => (
            <g key={v}><line x1={880} x2={905} y1={tH(v)} y2={tH(v)} stroke="rgba(255,255,255,0.6)" strokeWidth={3} />
              <text x={872} y={tH(v) + 10} textAnchor="end" fontFamily={BOLD} fontSize={26} fill="rgba(255,255,255,0.7)">{v}</text></g>
          ))}
          <text x={930} y={tubeTop - 50} textAnchor="middle" fontFamily={BLACK} fontSize={64} fill={C.saffron} style={{ textShadow: shadow }}>{Math.round(thermoT)}°C</text>
        </g>
      )}
      {/* bowl of dal */}
      {p.bowl && (
        <g opacity={easeOut((t - 1.2) / 0.4)} transform={`translate(0 ${(1 - easeOut((t - 1.2) / 0.4)) * 30})`}>
          <ellipse cx={170} cy={1000} rx={120} ry={30} fill="#e8b43a" />
          {Array.from({ length: 16 }).map((_, i) => <circle key={i} cx={80 + rnd(i) * 180} cy={992 + rnd(i + 4) * 18} r={7} fill="#c98a1c" stroke="#7a4f0a" strokeWidth={2} />)}
          <path d="M 50 1000 Q 170 1130 290 1000 Z" fill="#f2efe8" stroke="rgba(0,0,0,0.25)" strokeWidth={3} />
          <text x={170} y={1120} textAnchor="middle" fontFamily={XBOLD} fontSize={30} fill={C.white}>{p.bowl}</text>
        </g>
      )}
      {/* stamp */}
      {p.stamp && (
        <g transform={`translate(540 560) rotate(-6) scale(${1.8 - 0.8 * stampS})`} opacity={clamp(stampS * 1.5)}>
          <rect x={-360} y={-62} width={720} height={124} rx={18} fill="rgba(255,153,51,0.12)" stroke={C.saffron} strokeWidth={8} />
          <text x={0} y={22} textAnchor="middle" fontFamily={BLACK} fontSize={64} fill={C.saffron}>{p.stamp}</text>
        </g>
      )}
    </svg>
  );
};
