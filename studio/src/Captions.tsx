import { BLACK, C, easeOut, shadow } from "./theme";
import type { Chunk } from "./Reel";

// Same look as the map renderer's captions: Montserrat Black 84px, upper case, active word saffron.
export const Captions = ({ chunks, spans, t, T }: { chunks: Chunk[]; spans: [number, number][]; t: number; T: number }) => {
  if (!spans.some(([a, b]) => t >= a + 0.05 && t < b)) return null;
  const ch = chunks.find((c) => c.start <= t && t < c.hold);
  if (!ch || t >= T - 0.8) return null;
  const e = easeOut((t - ch.start) / 0.12);
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 1250 + (1 - e) * 16, display: "flex", flexWrap: "wrap",
      justifyContent: "center", columnGap: 22, rowGap: 0, opacity: 0.3 + 0.7 * e }}>
      {ch.words.map((w, i) => {
        const active = w.start - 0.03 <= t && t < w.end + 0.08;
        return (
          <span key={i} style={{ fontFamily: BLACK, fontSize: 84, lineHeight: "100px", color: active ? C.saffron : C.white,
            textShadow: shadow, textTransform: "uppercase" }}>{w.w}</span>
        );
      })}
    </div>
  );
};
