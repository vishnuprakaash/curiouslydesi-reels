import { AbsoluteFill, continueRender, delayRender, staticFile } from "remotion";
import { useEffect, useState } from "react";
import { Studio } from "./scenes/Studio";
import { BLACK, BOLD, C, XBOLD } from "./theme";
import type { Chunk, Scene } from "./Reel";

// Instagram cover (9:16, 1080x1920): one frozen studio scene of the reel + big click-bait hook text.
// The profile grid crops covers to the middle 1080x1440 (y 240-1680), so every word stays inside it.
export type CoverSpec = { text: string; highlight?: string; kicker?: string; focus?: number[]; scene?: Scene | null; chunks?: Chunk[] };
export type CoverProps = { cover: CoverSpec | null };

const useFonts = () => {
  const [h] = useState(() => delayRender("fonts"));
  useEffect(() => {
    const f = [[BLACK, "Montserrat-Black.ttf"], [XBOLD, "Montserrat-ExtraBold.ttf"], [BOLD, "Montserrat-Bold.ttf"]]
      .map(([n, file]) => new FontFace(n, `url(${staticFile("fonts/" + file)})`).load().then((ff) => document.fonts.add(ff)));
    Promise.all(f).then(() => continueRender(h));
  }, [h]);
};

// split into at most 3 balanced lines
const wrap = (text: string) => {
  if (text.includes("\n")) return text.split("\n").map((s) => s.trim()).filter(Boolean);
  const w = text.trim().split(/\s+/);
  const total = text.length;
  const n = total <= 12 ? 1 : total <= 26 ? 2 : 3;
  const lines: string[] = []; let cur = "";
  for (const word of w) {
    if (cur && (cur + " " + word).length > Math.ceil(total / n) + 3 && lines.length < n - 1) { lines.push(cur); cur = word; }
    else cur = cur ? cur + " " + word : word;
  }
  if (cur) lines.push(cur);
  return lines;
};

export const Cover = ({ cover }: CoverProps) => {
  useFonts();
  if (!cover) return null;
  const lines = wrap(String(cover.text || "").toUpperCase());
  const hl = (cover.highlight || "").toUpperCase().split(/\s+/).filter(Boolean);
  const longest = Math.max(...lines.map((l) => l.length), 1);
  const fs = Math.min(150, Math.floor(960 / (longest * 0.74)));
  const sc = cover.scene;
  return (
    <AbsoluteFill style={{ backgroundColor: "#050a18" }}>
      {sc && <AbsoluteFill style={{ transform: "translateY(-40px) scale(1.12)" }}><Studio scene={{ ...sc, headline: null }} dur={100000} enter={false} exit={false} chunks={cover.chunks} /></AbsoluteFill>}
      {/* darken top and bottom so the words pop on any picture */}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(4,8,23,1) 0%, rgba(4,8,23,0.9) 6%, rgba(4,8,23,0.0) 24%, rgba(4,8,23,0.0) 58%, rgba(4,8,23,0.92) 74%, rgba(4,8,23,0.97) 100%)" }} />
      {cover.focus && (
        <div style={{ position: "absolute", left: cover.focus[0] - 120, top: cover.focus[1] - 120, width: 240, height: 240, borderRadius: 999,
          border: `12px solid ${C.chili}`, boxShadow: `0 0 30px ${C.chili}, inset 0 0 20px rgba(240,84,70,0.6)` }} />
      )}
      {cover.kicker && (
        <div style={{ position: "absolute", top: 290, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <div style={{ fontFamily: BLACK, fontSize: 52, color: "#111", background: C.saffron, padding: "10px 34px", borderRadius: 18,
            transform: "rotate(-2deg)", boxShadow: "0 8px 24px rgba(0,0,0,0.5)", textTransform: "uppercase" }}>{cover.kicker}</div>
        </div>
      )}
      <div style={{ position: "absolute", left: 40, right: 40, bottom: 1920 - 1640, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
        {lines.map((ln, i) => (
          <div key={i} style={{ display: "flex", gap: fs * 0.22, justifyContent: "center", flexWrap: "nowrap" }}>
            {ln.split(" ").map((w, j) => {
              const on = hl.includes(w.replace(/[^A-Z0-9%₹°+?!]/g, "")) || hl.includes(w);
              return (
                <span key={j} style={{ fontFamily: BLACK, fontSize: fs, lineHeight: `${fs * 1.08}px`, color: on ? "#111" : "#fff",
                  background: on ? "rgb(255,214,0)" : "transparent", padding: on ? `0 ${fs * 0.12}px` : 0, borderRadius: on ? 14 : 0,
                  transform: on ? "rotate(-2deg)" : undefined,
                  textShadow: on ? "none" : "0 0 3px #000, 3px 3px 0 #000, -3px 3px 0 #000, 3px -3px 0 #000, -3px -3px 0 #000, 0 8px 0 #000, 0 12px 30px rgba(0,0,0,0.85)" }}>{w}</span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
