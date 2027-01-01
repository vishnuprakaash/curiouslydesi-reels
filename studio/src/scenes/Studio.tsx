import { AbsoluteFill, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BLACK, BOLD, C, H, XBOLD, col, shadow } from "../theme";

// content band (matches pipeline/gate.py LAYOUTS portrait content_band): nothing a studio scene draws may go below this
const CONTENT_BOTTOM = 1180, CONTENT_SHIFT = 40;
import { Pot } from "./Pot";
import { Diorama, Stamp } from "./Diorama";
import { Aerial } from "./Aerial";
import { Iso } from "./Iso";
import { Timeline } from "./Timeline";
import { Layers } from "./Layers";
import { Flow } from "./Flow";
import { Chart } from "./Chart";
import { Scale } from "./Scale";
import { Cutout } from "./Cutout";

// Film-style clips (3D / shader looks) are rendered before Remotion by pipeline/anim_clips.py into
// public/clips/s<scene index>.mp4 and simply played full-frame here; they carry their own text.
export const CLIP_KINDS = ["horizon", "vox", "breakdown3d", "route", "game"];
// C++ cutaways (cpp3d/, pipeline/cpp_clips.py) are the same kind of clip but they always DISSOLVE in and out (never the circle reveal)
// and play from their first frame, because their action is timed to spoken words inside the scene.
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

const Kind = ({ st, at }: { st: any; at: (w?: string, fb?: number) => number }) => (
  <>
    {st.kind === "pot" && <Pot {...st} />}
    {st.kind === "diorama" && <Diorama {...st} at={at} />}
    {st.kind === "aerial" && <Aerial {...st} at={at} />}
    {st.kind === "iso" && <Iso {...st} at={at} />}
    {st.kind === "timeline" && <Timeline {...st} at={at} />}
    {st.kind === "layers" && <Layers {...st} at={at} />}
    {st.kind === "flow" && <Flow {...st} at={at} />}
    {st.kind === "chart" && <Chart {...st} at={at} />}
    {st.kind === "scale" && <Scale {...st} at={at} />}
    {st.kind === "cutout" && <Cutout {...st} at={at} />}
  </>
);

// Before/after: shows `before`, then a glowing divider sweeps across on the word `at` revealing `after`.
const Wipe = ({ st, at }: { st: any; at: (w?: string, fb?: number) => number }) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig(); const t = f / fps;
  const t0 = at(st.at, 1.4), u = interpolate(t, [t0, t0 + 1.1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const e = u * u * (3 - 2 * u), xd = 1080 * e;
  const tag = (txt: string, x: number, c: string, o: number) => txt ? (
    <div style={{ position: "absolute", top: 490, ...(x < 0 ? { right: 40 } : { left: x }), padding: "6px 18px", borderRadius: 14, background: "rgba(5,10,24,0.8)",
      border: `3px solid ${c}`, fontFamily: XBOLD, fontSize: 36, color: c, opacity: o }}>{String(txt).toUpperCase()}</div>) : null;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ clipPath: `inset(0 0 0 ${xd}px)` }}><Kind st={st.before || {}} at={() => -1} /></AbsoluteFill>
      <AbsoluteFill style={{ clipPath: `inset(0 ${1080 - xd}px 0 0)` }}><Kind st={st.after || {}} at={(w?: string, fb = 0.3) => (w ? at(w, t0 + fb) : t0 + fb)} /></AbsoluteFill>
      {e > 0 && e < 1 && <div style={{ position: "absolute", left: xd - 4, top: 470, width: 8, height: 760, background: C.saffron, boxShadow: `0 0 24px ${C.saffron}` }} />}
      {tag(st.before_label, 40, C.white, 1 - e)}
      {tag(st.after_label, -1, C.saffron, e)}
    </AbsoluteFill>
  );
};

export const Studio = ({ scene, dur, enter, exit, dissolve = 0, chunks }: { scene: Scene; dur: number; enter: boolean; exit: boolean; dissolve?: number; chunks?: Chunk[] }) => {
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
  const op = (exit ? interpolate(f, [dur - 8, dur], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1)
    * (dissolve ? interpolate(f, [0, dissolve], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1);
  const st = scene.studio || {};
  if (st.kind === "cpp") {
    const fin = enter ? interpolate(f, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
    const t = f / 30;
    return (
      <AbsoluteFill style={{ opacity: op * fin, backgroundColor: "#050a18" }}>
        <OffthreadVideo src={staticFile(`clips/s${scene.i}.mp4`)} muted />
        <div style={{ position: "absolute", left: 60, top: 150, fontFamily: XBOLD, fontSize: 32, color: "rgba(255,255,255,0.85)", textShadow: shadow }}>@curiouslydesi</div>
        {(st.labels || []).map((lb: any, k: number) => {
          const t0 = at(lb.at, 0.3), p = spring({ frame: f - Math.round(t0 * 30), fps: 30, config: { damping: 14, stiffness: 170 } });
          if (t < t0) return null;
          return (
            <div key={k} style={{ position: "absolute", top: lb.y ?? 600, left: lb.side === "r" ? 540 : 0, width: 540, textAlign: "center", transform: `scale(${0.8 + 0.2 * p})`, opacity: p }}>
              <span style={{ display: "inline-block", padding: "8px 26px", borderRadius: 16, background: "rgba(5,10,24,0.78)", border: `3px solid ${col(lb.color || "saffron")}`,
                fontFamily: XBOLD, fontSize: 40, color: col(lb.color || "saffron"), textTransform: "uppercase" }}>{lb.text}</span>
            </div>
          );
        })}
      </AbsoluteFill>
    );
  }
  if (CLIP_KINDS.includes(st.kind)) {
    // the clip ends on its payoff: if the scene is shorter than the clip, skip into it
    const skip = Math.max(0, Math.round(((st._clip_len ?? 0) - dur / 30) * 30));
    return (
      <AbsoluteFill style={{ clipPath: `circle(${r}% at 50% 48%)`, opacity: op, backgroundColor: "#050a18" }}>
        <AbsoluteFill style={{ clipPath: `inset(0 0 ${H - CONTENT_BOTTOM}px 0)`, WebkitMaskImage: `linear-gradient(to bottom, black ${CONTENT_BOTTOM - 120}px, transparent ${CONTENT_BOTTOM}px)` }}>
          <OffthreadVideo src={staticFile(`clips/s${scene.i}.mp4`)} startFrom={skip} muted />
        </AbsoluteFill>
        {/* same brand mark as every other scene, so the clip reads as part of the reel */}
        <div style={{ position: "absolute", left: 60, top: 150, fontFamily: XBOLD, fontSize: 32, color: "rgba(255,255,255,0.85)", textShadow: shadow }}>@curiouslydesi</div>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ clipPath: `circle(${r}% at 50% 48%)`, opacity: op }}>
      <Background />
      <div style={{ position: "absolute", left: 60, top: 150, fontFamily: XBOLD, fontSize: 32, color: "rgba(255,255,255,0.75)" }}>@curiouslydesi</div>
      {scene.headline && <Headline hl={scene.headline} />}
      {/* Dec 31 (Vishnu: illustrations overlap text): picture content lives above the caption zone (captions start at y 1250).
          Shifted up a little and hard-clipped at CONTENT_BOTTOM so nothing a scene draws can ever reach the captions. */}
      <AbsoluteFill style={{ clipPath: `inset(0 0 ${H - CONTENT_BOTTOM}px 0)` }}>
        <AbsoluteFill style={{ transform: `translateY(${-CONTENT_SHIFT}px)` }}>
          {st.kind === "wipe" ? <Wipe st={st} at={at} /> : <Kind st={st} at={at} />}
        </AbsoluteFill>
      </AbsoluteFill>
      {st.stamp && st.kind !== "pot" && <Stamp text={String(st.stamp).toUpperCase()} t0={at(st.stamp_at, 1.0)} />}
    </AbsoluteFill>
  );
};
