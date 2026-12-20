// Bakes assets/gm_px.png: the GM as a small full-body sprite for the panel's header, in the poses of the cast.
//
// The poses are cut out of a reference sprite sheet (2080 x 2016, not part of this repository: the author's
// own picture) and turned into pixels with codixel's core (https://github.com/mankidev/codixel),
// his mustard coat dyed in the hat's black and gold:
//
//   node tools/pixelart/gm-sprite.cjs <codixel>/core/pixel.js <reference.png> [preview.png]
//
// Each pose: its box on the sheet, the background and the water drawn over the hands removed, reduced to
// 82 px of height, the size it is drawn at (a cell takes its commonest color when one clearly wins, the average
// otherwise, on one palette for all poses), loose specks removed, a dark outline, then placed in an 84 x 84 frame
// on a clear background with the feet on its bottom row.
// The frames go side by side: ready, gathering, leaning back, release.
const path = require("path"), [CORE, REF, PREVIEW] = process.argv.slice(2);
if (!CORE || !REF) { console.error("usage: node tools/pixelart/gm-sprite.cjs <codixel core/pixel.js> <reference.png> [preview.png]"); process.exit(1); }
const P = require(path.resolve(CORE)), ref = P.load(REF);
const H = 82, BOX = 84, NCOL = 40, FEET_X = 33, INK = [14, 12, 18];
// box on the sheet [x, y, w, h]; water: the local x from which only hands and sleeves are kept
const POSES = {
  ready: { box: [1040, 660, 178, 330] },
  release: { box: [55, 1085, 215, 335], water: 150 },
};
const lum = (r, g, b) => 0.299 * r + 0.587 * g + 0.114 * b;

function cut({ box: [x0, y0, w, h], water }) {
  const c = P.crop(ref, x0, y0, w, h), n = w * h, bg = new Uint8Array(n), q = [];
  // the sheet's background is dark and bluish, its grid lines a little darker; the sprites' own darks are
  // either darker (outline, hat) or lighter (trousers), so a fill from the border stops at the figure
  const isBg = (i) => { const [r, g, b] = P.unpack(c.px[i]), l = lum(r, g, b); return l > 16 && l < 44 && b - r > 4 && Math.max(r, g, b) - Math.min(r, g, b) < 30; };
  const push = (i) => { if (!bg[i] && isBg(i)) { bg[i] = 1; q.push(i); } };
  for (let x = 0; x < w; x++) { push(x); push((h - 1) * w + x); }
  for (let y = 0; y < h; y++) { push(y * w); push(y * w + w - 1); }
  while (q.length) {
    const i = q.pop(), x = i % w, y = (i / w) | 0;
    if (x > 0) push(i - 1);
    if (x < w - 1) push(i + 1);
    if (y > 0) push(i - w);
    if (y < h - 1) push(i + w);
  }
  for (let i = 0; i < n; i++) if (bg[i]) c.px[i] = 0;
  if (water != null)
    for (let y = 0; y < h; y++)
      for (let x = water; x < w; x++) {
        const i = y * w + x;
        if (!(c.px[i] >>> 24)) continue;
        const [r, g, b] = P.unpack(c.px[i]), skin = r > 140 && r > g + 15 && g > b, dark = lum(r, g, b) < 45, coat = r > b + 25 && g > b + 10;
        if (!(skin || dark || coat)) c.px[i] = 0;
      }
  return dress(P.trim(P.erode(c, 1), 0));
}

/** The coat in the colors of the hat: its mustard becomes the hat's near-black, shade for shade, and the lit
 *  edges stay gold, as the hat's own lines. Skin is redder than the cloth, and the hat (above its white band) is left alone. */
const GOLD = [214, 170, 84], CLOTH = [[17, 15, 22], [27, 24, 34], [40, 36, 49], [56, 51, 66], [74, 68, 84]];
function dress(c) {
  const white = (v) => { const [r, g, b] = P.unpack(v); return v >>> 24 && lum(r, g, b) > 185 && Math.abs(r - b) < 40; };
  let band = 0;
  for (; band < c.h; band++) { let n = 0; for (let x = 0; x < c.w; x++) if (white(c.px[band * c.w + x])) n++; if (n > 12) break; }
  for (let y = band + Math.round(c.h * 0.17); y < c.h; y++)
    for (let x = 0; x < c.w; x++) {
      const i = y * c.w + x, v = c.px[i];
      if (!(v >>> 24)) continue;
      const [r, g, b] = P.unpack(v), l = lum(r, g, b);
      if (r - b < 18 || g - b < 6) continue;                  // trousers, boots, shirt, lining
      if (l > 120 && (r - g) > 0.62 * (r - b)) continue;      // skin
      if (r - b > 105 && l > 138) { c.px[i] = P.col(GOLD); continue; }   // the lit edge: gold
      const t = Math.max(0, Math.min(0.999, (l - 28) / 125)) * (CLOTH.length - 1), k = Math.floor(t), f = t - k;
      c.px[i] = P.col(CLOTH[k].map((p, j) => Math.round(p + (CLOTH[k + 1][j] - p) * f)));
    }
  return c;
}

/** Reduce to height h: the cell's commonest palette color when it clearly wins, else the nearest to its average. */
function reduce(c, pal, h) {
  const q = P.quantize(c, NCOL, { palette: pal }).buf, w = Math.max(1, Math.round((c.w * h) / c.h)), out = new P.Buf(w, h), sx = c.w / w, sy = c.h / h;
  const near = (rgb) => pal.reduce((best, p) => (P.dist2(p, rgb) < P.dist2(best, rgb) ? p : best), pal[0]);
  const gold = P.col(near(GOLD));
  for (let Y = 0; Y < h; Y++)
    for (let X = 0; X < w; X++) {
      const votes = new Map(), sum = [0, 0, 0];
      let solid = 0, all = 0;
      for (let y = Math.floor(Y * sy); y < Math.ceil((Y + 1) * sy); y++)
        for (let x = Math.floor(X * sx); x < Math.ceil((X + 1) * sx); x++) {
          all++;
          const v = q.px[y * q.w + x];
          if (!(v >>> 24)) continue;
          solid++;
          votes.set(v, (votes.get(v) || 0) + 1);
          const o = P.unpack(c.px[y * c.w + x]);
          sum[0] += o[0]; sum[1] += o[1]; sum[2] += o[2];
        }
      if (solid < all * 0.45) continue;
      const [top, n] = [...votes].sort((a, b) => b[1] - a[1])[0];
      // thin gold lines must not break up
      out.px[Y * w + X] = (votes.get(gold) || 0) >= solid * 0.3 ? gold : n >= solid * 0.55 ? top : P.col(near(sum.map((v) => v / solid)));
    }
  return out;
}

const cuts = Object.fromEntries(Object.entries(POSES).map(([k, p]) => [k, cut(p)]));
// one palette for every pose, from all of them together at full size
const wide = Object.values(cuts).reduce((a, c) => a + c.w, 0), tall = Math.max(...Object.values(cuts).map((c) => c.h)), all = new P.Buf(wide, tall);
let ox = 0;
for (const c of Object.values(cuts)) { for (let y = 0; y < c.h; y++) for (let x = 0; x < c.w; x++) all.px[y * wide + ox + x] = c.px[y * c.w + x]; ox += c.w; }
const pal = P.quantize(all, NCOL).palette;

/** Takes the loose specks away (drops of water, bits of the sheet's grid). A boot parted from its leg by the
 *  dark line between them is larger than that and stays. */
function noSpecks(s, min = 12) {
  const seen = new Uint8Array(s.w * s.h);
  for (let k = 0; k < seen.length; k++) {
    if (seen[k] || !(s.px[k] >>> 24)) continue;
    const part = [k]; seen[k] = 1;
    for (let n = 0; n < part.length; n++)
      for (let dy = -1; dy <= 1; dy++)
        for (let dx = -1; dx <= 1; dx++) {
          const x = (part[n] % s.w) + dx, y = ((part[n] / s.w) | 0) + dy, i = y * s.w + x;
          if (x < 0 || y < 0 || x >= s.w || y >= s.h || seen[i] || !(s.px[i] >>> 24)) continue;
          seen[i] = 1; part.push(i);
        }
    if (part.length < min) for (const i of part) s.px[i] = 0;
  }
  return s;
}

function frame(c, dx = 0) {
  const s = P.outline(noSpecks(reduce(c, pal, H)), INK), f = new P.Buf(BOX, BOX);
  // the middle of the feet at the same column in every pose
  let sum = 0, n = 0;
  for (let y = s.h - 4; y < s.h; y++) for (let x = 0; x < s.w; x++) if (s.px[y * s.w + x] >>> 24) { sum += x; n++; }
  const x0 = Math.round(FEET_X - sum / n) + dx, y0 = BOX - s.h;
  let hand = null;
  for (let y = 0; y < s.h; y++)
    for (let x = 0; x < s.w; x++) {
      const v = s.px[y * s.w + x], X = x0 + x, Y = y0 + y;
      if (!(v >>> 24) || X < 0 || Y < 0 || X >= BOX || Y >= BOX) continue;
      f.px[Y * BOX + X] = v;
      if (Y > 25 && Y < 60 && (!hand || X > hand[0])) hand = [X, Y];
    }
  return { f, hand };
}
const FRAMES = [["ready", cuts.ready, 0], ["gather", cuts.ready, 1], ["back", cuts.ready, -3], ["release", cuts.release, 0]].map(([name, c, dx]) => ({ name, ...frame(c, dx) }));
const sheet = new P.Buf(BOX * FRAMES.length, BOX);
FRAMES.forEach(({ f }, k) => { for (let y = 0; y < BOX; y++) for (let x = 0; x < BOX; x++) sheet.px[y * sheet.w + k * BOX + x] = f.px[y * BOX + x]; });
P.save(sheet, path.resolve(__dirname, "../../assets/gm_px.png"));
console.log(`gm_px.png: frame ${BOX}x${BOX}, poses ${FRAMES.map((f) => f.name).join(" ")}; rightmost hand pixel per pose: ${FRAMES.map((f) => f.name + " " + f.hand).join(" | ")}; colors ${P.colorCount(sheet).length}`);
if (PREVIEW) P.save(P.sheet([...Object.entries(cuts).map(([k, c]) => ({ buf: c, label: k.toUpperCase() + " CUT", scale: 1 })), ...FRAMES.map(({ name, f }) => ({ buf: f, label: name.toUpperCase(), scale: 4 })), ...FRAMES.map(({ name, f }) => ({ buf: f, label: name + " 1X", scale: 1 }))], { cols: 5, gap: 10 }), PREVIEW);
