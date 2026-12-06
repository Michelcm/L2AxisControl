// The panel's small static sprites, placed by hand on a 16 px grid, and the compass that turns while the
// map is built. One atlas (assets/px_sprites.png), 8 cells of 16 x 16 per row:
//   row 0: the compass, 8 steps of its needle        row 1: hourglass, open chest, scroll
//   row 2: the wave ornament of the About dialog (41 x 9, from the left)
// The palette is the panel's bronze and gold plus the water ramp of the Hydro Blast.
export const CELL = 16, COLS = 8, ROWS = 3;
export const WAVE = { x: 0, y: 32, w: 41, h: 9 };
const PAL = {
  o: "#2a2118", b: "#6a5c3e", g: "#c9a55a", h: "#f0cf7e", p: "#f6e6b4", q: "#d9c48c",
  n: "#232a7e", u: "#276ac7", c: "#5ebfdf", l: "#a5e6e1", w: "#ffffff", k: "#16130e",
};
const HOURGLASS = [
  ".hhhhhhhhhhhhhg.",
  ".bggggggggggggb.",
  "..l..........c..",
  "..l..........c..",
  "...l........c...",
  "....l......c....",
  ".....l....c.....",
  "......l..c......",
  "......l..c......",
  ".....l.u..c.....",
  "....l......c....",
  "...l...u....c...",
  "..l...cuuc...c..",
  "..lcuuuuuuuunc..",
  ".hhhhhhhhhhhhhg.",
  ".bggggggggggggb.",
];
const CHEST = [
  "................",
  "....gggggggg....",
  "...ghhhhhhhhg...",
  "..gbbbbbbbbbbg..",
  "..gbbbbbbbbbbg..",
  "..gggggggggggg..",
  "..kkkkkkkkkkkk..",
  "..kkkkkkkkkkkk..",
  ".hhhhhhhhhhhhhg.",
  ".gbbbbbhhbbbbbg.",
  ".gbbbbbhgbbbbbg.",
  ".gbbbbbbbbbbbbg.",
  ".gbbbbbbbbbbbbg.",
  ".gggggggggggggb.",
  "..o..........o..",
  "................",
];
const SCROLL = [
  "................",
  ".hhhhhhhhhhhhhh.",
  "gggggggggggggggb",
  ".bbbbbbbbbbbbbb.",
  "..pppppppppppq..",
  "..pppppppppppq..",
  "..pbbbbbbbpppq..",
  "..pppppppppppq..",
  "..pbbbbbpppppq..",
  "..pppppppppppq..",
  "..pppppppppppq..",
  "..pppppppppppq..",
  ".hhhhhhhhhhhhhh.",
  "gggggggggggggggb",
  ".bbbbbbbbbbbbbb.",
  "................",
];
const DROP = [
  "..c..",
  "..c..",
  ".lcu.",
  ".lcu.",
  "lwcuu",
  "lccun",
  ".cun.",
];

const abgr = (h) => (0xff000000 | (parseInt(h.slice(5, 7), 16) << 16) | (parseInt(h.slice(3, 5), 16) << 8) | parseInt(h.slice(1, 3), 16)) >>> 0;

/** The whole atlas as pixels (Uint32Array, 0xAABBGGRR, 0 where clear) with its width and height. */
export function drawAtlas() {
  const w = CELL * COLS, h = CELL * ROWS, px = new Uint32Array(w * h);
  const set = (x, y, ch) => { if (ch !== "." && x >= 0 && y >= 0 && x < w && y < h) px[y * w + x] = abgr(PAL[ch]); };
  const grid = (rows, x0, y0) => rows.forEach((row, j) => [...row].forEach((ch, i) => set(x0 + i, y0 + j, ch)));
  // the compass: a gold ring on a dark face, a mark at north, and a needle with a cyan tip pointing 8 ways
  const DIR = [[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]];
  for (let f = 0; f < 8; f++) {
    const x0 = f * CELL, cx = 7, cy = 7;
    for (let y = 0; y < 15; y++)
      for (let x = 0; x < 15; x++) {
        const d = Math.hypot(x - cx, y - cy);
        if (d <= 7.3) set(x0 + x, y, d > 6.2 ? (x + y < 12 ? "h" : x + y > 17 ? "b" : "g") : d > 5.4 ? "o" : "k");
      }
    for (const [mx, my] of [[7, 2], [12, 7], [7, 12], [2, 7]]) set(x0 + mx, my, mx === 7 && my === 2 ? "h" : "b");
    const [dx, dy] = DIR[f], n = dx && dy ? 3 : 4;
    for (let i = 1; i <= n - 1; i++) set(x0 + cx - dx * i, cy - dy * i, "b");
    for (let i = 1; i <= n; i++) set(x0 + cx + dx * i, cy + dy * i, i === n ? "l" : "c");
    set(x0 + cx, cy, "w");
  }
  grid(HOURGLASS, 0, 16);
  grid(CHEST, 16, 16);
  grid(SCROLL, 32, 16);
  // the wave ornament: a drop between two wave trains that mirror each other and thin out toward the ends
  const mid = WAVE.x + 20;
  grid(DROP, mid - 2, WAVE.y + 1);
  for (let i = 5; i <= 20; i++) {
    const y = WAVE.y + 4 + Math.round(1.5 * Math.sin(i * 0.6 + 0.3)), rising = Math.cos(i * 0.6 + 0.3) < 0;
    for (const s of [-1, 1]) {
      set(mid + s * i, y, i > 17 ? "u" : rising ? "l" : "c");
      if (i <= 15) set(mid + s * i, y + 1, i > 11 ? "n" : "u");
    }
  }
  return { w, h, px };
}
