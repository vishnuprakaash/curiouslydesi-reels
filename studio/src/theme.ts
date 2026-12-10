export const W = 1080, H = 1920, FPS = 30;
export const C: Record<string, string> = {
  saffron: "rgb(255,153,51)", teal: "rgb(64,214,200)", white: "#fff", gold: "rgb(255,214,120)",
  chili: "rgb(240,84,70)", leaf: "rgb(130,225,120)", sky: "rgb(120,190,255)",
};
export const col = (n?: string, d = C.saffron) => (n && C[n.toLowerCase()]) || d;
export const BLACK = "MontBlack", XBOLD = "MontXBold", BOLD = "MontBold";
export const shadow = "0 4px 18px rgba(0,0,0,0.55), 0 2px 4px rgba(0,0,0,0.6)";
export const clamp = (v: number, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const easeOut = (x: number) => 1 - Math.pow(1 - clamp(x), 3);
