import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, C, XBOLD, clamp, col } from "./theme";
import type { Chunk, Scene } from "./Reel";

// "Show what you say" (Vishnu, Dec 18): big pictograms that pop on the exact spoken word, on top of
// any scene (mostly map scenes, so the map is never blank while the voice names something showable).
// show: [{icon, label?, at?, strike?, strike_at?, count?, color?}]  up to 4 per scene.
//   strike: true draws a red cross over it on strike_at (default: at + 0.6 s): "no machines".
//   count: repeat the icon (2-12) as a pictogram, popping one by one: "tonnes of fish".
type Item = { icon: string; label?: string; at?: string; strike?: boolean; strike_at?: string; count?: number; color?: string };

const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");

export const Show = ({ scene, chunks }: { scene: Scene & { show?: Item[]; show_y?: number }; chunks: Chunk[] }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps + scene.t0;
  const words = chunks.flatMap((c) => c.words).filter((w) => w.start >= scene.t0 - 0.05 && w.start < scene.t1);
  const at = (w: string | undefined, fb: number) => {
    if (!w) return scene.t0 + fb;
    const k = norm(String(w).split(/\s+/)[0]);
    const hit = words.find((x) => norm(x.w) === k) || words.find((x) => norm(x.w).startsWith(k));
    return hit ? hit.start : scene.t0 + fb;
  };
  const items = (scene.show || []).slice(0, 4), n = items.length;
  if (!n) return null;
  const slot = Math.min(420, 1000 / n), y0 = scene.show_y ?? 640;   // between the headline and the map's centre
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
      {items.map((it, i) => {
        const t0 = at(it.at, 0.3 + i * 0.5), x = 540 + (i - (n - 1) / 2) * slot;
        const s = spring({ frame: Math.round((t - t0) * fps), fps, config: { damping: 11, stiffness: 170 } });
        if (s <= 0.01) return null;
        const c = col(it.color, C.white), bob = Math.sin(t * 2.2 + i) * 6;
        const ts = it.strike ? at(it.strike_at, -1) : -1, st = it.strike ? clamp((t - (ts > scene.t0 ? ts : t0 + 0.6)) / 0.35) : 0;
        const cnt = Math.max(1, Math.min(12, it.count || 1));
        const big = cnt > 1 ? 70 : n > 2 ? 120 : 150;
        const icons = Array.from({ length: cnt }).map((_, j) => {
          const cols = Math.min(cnt, n > 1 ? 3 : 4), r = Math.floor(j / cols), cc = j % cols, rows = Math.ceil(cnt / cols);
          const ix = (cc - (Math.min(cols, cnt - r * cols) - 1) / 2) * big * 1.05, iy = (r - (rows - 1) / 2) * big * 1.0;
          const sj = spring({ frame: Math.round((t - t0 - j * 0.08) * fps), fps, config: { damping: 11, stiffness: 190 } });
          return sj > 0.01 ? <text key={j} x={ix} y={iy + big * 0.35} textAnchor="middle" fontSize={big * sj} opacity={1 - st * 0.45}>{it.icon}</text> : null;
        });
        const R = cnt > 1 ? big * 1.9 : big * 0.72;
        return (
          <g key={i} transform={`translate(${x} ${y0 + bob}) scale(${0.6 + 0.4 * clamp(s, 0, 1.1)})`} opacity={clamp(s * 1.5)}>
            {cnt === 1 && <circle cx={0} cy={0} r={R} fill="rgba(5,10,24,0.55)" stroke={c} strokeWidth={5} />}
            {icons}
            {st > 0 && <g stroke={C.chili} strokeWidth={18} strokeLinecap="round" style={{ filter: `drop-shadow(0 0 10px ${C.chili})` }}>
              <line x1={-R * 0.8} y1={-R * 0.8} x2={-R * 0.8 + R * 1.6 * st} y2={-R * 0.8 + R * 1.6 * st} />
              {st > 0.5 && <line x1={R * 0.8} y1={-R * 0.8} x2={R * 0.8 - R * 1.6 * (st - 0.5) * 2} y2={-R * 0.8 + R * 1.6 * (st - 0.5) * 2} />}
            </g>}
            {it.label && <text x={0} y={(cnt > 1 ? R * 0.75 : R) + 58} textAnchor="middle" fontFamily={it.label.length > 10 ? XBOLD : BLACK} fontSize={Math.min(n > 2 ? 34 : 44, (slot * 0.95) / Math.max(1, it.label.length * 0.68))}
              fill={st > 0.5 ? C.chili : c} stroke="rgba(0,0,0,0.6)" strokeWidth={6} paintOrder="stroke">{it.label.toUpperCase()}</text>}
          </g>
        );
      })}
    </svg>
  );
};
