import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, BOLD, C, XBOLD, col, shadow } from "../theme";
import { Pot } from "./Pot";
import { Diorama, Stamp } from "./Diorama";
import { Aerial } from "./Aerial";
import type { Chunk, Scene } from "../Reel";

const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");

const Background = () => {
  const f = useCurrentFrame();
  const off = (f * 0.6) % 90;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 38%, #16294f 0%, #0a1430 55%, #040817 100%)" }} />
      <AbsoluteFill style={{
        backgroundImage: "linear-gradient(rgba(120,190,255,0.07) 2px, transparent 2px), linear-gradient(90deg, rgba(120,190,255,0.07) 2px, transparent 2px)",
        backgroundSize: "90px 90px", backgroundPosition: `${off}px ${off}px`,
        maskImage: "radial-gradient(80% 60% at 50% 45%, black 30%, transparent 100%)",
      }} />
      <AbsoluteFill style={{ background: "radial-gradient(40% 25% at 50% 52%, rgba(255,153,51,0.10), transparent 70%)" }} />
    </AbsoluteFill>
  );
};

const Headline = ({ hl }: { hl: any }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = spring({ frame: f - 4, fps, config: { damping: 14, stiffness: 160 } });
  return (
    <div style={{ position: "absolute", top: 250, left: 40, right: 40, textAlign: "center", transform: `scale(${0.85 + 0.15 * s})`, opacity: s }}>
      <div style={{ fontFamily: BLACK, fontSize: String(hl.text).length > 13 ? 76 : 92, whiteSpace: "nowrap", color: col(hl.color), textShadow: shadow, textTransform: "uppercase", lineHeight: "104px" }}>{hl.text}</div>
      {hl.sub && <div style={{ fontFamily: XBOLD, fontSize: 40, color: C.white, opacity: 0.9, marginTop: 6, textShadow: shadow, textTransform: "uppercase" }}>{hl.sub}</div>}
    </div>
  );
};

export const Studio = ({ scene, dur, enter, exit, chunks }: { scene: Scene; dur: number; enter: boolean; exit: boolean; chunks?: Chunk[] }) => {
  // seconds from scene start at which a spoken word (first match inside this scene) begins
  const words = (chunks || []).flatMap((c) => c.words).filter((w) => w.start >= scene.t0 - 0.05 && w.start < scene.t1);
  const at = (w?: string, fallback = 0.3) => {
    if (!w) return fallback;
    const target = norm(String(w).split(/\s+/)[0]);
    const hit = words.find((x) => norm(x.w) === target) || words.find((x) => norm(x.w).startsWith(target));
    return hit ? Math.max(0, hit.start - scene.t0) : fallback;
  };
  const f = useCurrentFrame();
  const r = enter ? interpolate(f, [0, 12], [0, 150], { extrapolateRight: "clamp", extrapolateLeft: "clamp" }) : 150;
  const op = exit ? interpolate(f, [dur - 8, dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const st = scene.studio || {};
  return (
    <AbsoluteFill style={{ clipPath: `circle(${r}% at 50% 48%)`, opacity: op }}>
      <Background />
      <div style={{ position: "absolute", left: 60, top: 150, fontFamily: XBOLD, fontSize: 32, color: "rgba(255,255,255,0.75)" }}>@curiouslydesi</div>
      {scene.headline && <Headline hl={scene.headline} />}
      {st.kind === "pot" && <Pot {...st} />}
      {st.kind === "diorama" && <Diorama {...st} at={at} />}
      {st.kind === "aerial" && <Aerial {...st} at={at} />}
      {st.stamp && st.kind !== "pot" && <Stamp text={String(st.stamp).toUpperCase()} t0={at(st.stamp_at, 1.0)} />}
    </AbsoluteFill>
  );
};
