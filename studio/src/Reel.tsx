import { AbsoluteFill, Audio, OffthreadVideo, Sequence, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";
import { useEffect, useState } from "react";
import { Studio } from "./scenes/Studio";
import { Captions } from "./Captions";
import { Show } from "./Show";
import { BLACK, BOLD, FPS, XBOLD } from "./theme";

export type Word = { w: string; start: number; end: number };
export type Chunk = { words: Word[]; start: number; hold: number };
export type Scene = { i: number; t0: number; t1: number; studio?: any; headline?: any; show?: any[] };
export type Plan = { T: number; scenes: Scene[]; chunks: Chunk[] };
export type ReelProps = { plan: Plan | null };

const useFonts = () => {
  const [h] = useState(() => delayRender("fonts"));
  useEffect(() => {
    const f = [[BLACK, "Montserrat-Black.ttf"], [XBOLD, "Montserrat-ExtraBold.ttf"], [BOLD, "Montserrat-Bold.ttf"]]
      .map(([n, file]) => new FontFace(n, `url(${staticFile("fonts/" + file)})`).load().then((ff) => document.fonts.add(ff)));
    Promise.all(f).then(() => continueRender(h));
  }, [h]);
};

export const Reel = ({ plan }: ReelProps) => {
  useFonts();
  const frame = useCurrentFrame();
  if (!plan) return null;
  const sc = plan.scenes;
  const studioSpans = sc.filter((s) => s.studio).map((s) => [s.t0, s.t1] as [number, number]);
  return (
    <AbsoluteFill style={{ backgroundColor: "#050a18" }}>
      <OffthreadVideo src={staticFile("map.mp4")} muted />
      {sc.map((s, k) => {
        if (!s.studio) return null;
        const prevStudio = k > 0 && !!sc[k - 1].studio, nextStudio = k + 1 < sc.length && !!sc[k + 1].studio;
        // studio -> studio: the next scene dissolves in over this one (XF frames), so a change of style
        // never hard-cuts; map -> studio opens with the circle reveal, studio -> map fades out.
        const XF = 10;
        const from = Math.round(s.t0 * FPS), dur = Math.max(1, Math.round((s.t1 - s.t0) * FPS) + (nextStudio ? XF : 8));
        return (
          <Sequence key={k} from={from} durationInFrames={dur}>
            <Studio scene={s} dur={dur} enter={!prevStudio} exit={!nextStudio} dissolve={prevStudio ? XF : 0} chunks={plan.chunks} />
          </Sequence>
        );
      })}
      {sc.map((s, k) => s.show && s.show.length ? (
        <Sequence key={"show" + k} from={Math.round(s.t0 * FPS)} durationInFrames={Math.max(1, Math.round((s.t1 - s.t0) * FPS))}>
          <Show scene={s} chunks={plan.chunks} />
        </Sequence>) : null)}
      <Captions chunks={plan.chunks} spans={studioSpans} t={frame / FPS} T={plan.T} />
      <Audio src={staticFile("mix.wav")} />
    </AbsoluteFill>
  );
};
