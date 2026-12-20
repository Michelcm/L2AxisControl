// Bakes the panel's pixel art into sprite sheets under assets/: the effects (drawn with pixelfx) and the
// small static sprites (sprites.mjs). The GM's sprite has its own script, gm-sprite.cjs.
//
// The effects are written for pixelfx (https://github.com/patch-gg/pixelfx, MIT), which is not part of this
// repository. Clone it anywhere and run, from the panel's folder:
//
//   node tools/pixelart/render.mjs <path to the pixelfx checkout>
//
// Each effect file here is copied into the checkout (src/fx/water/), drawn frame by frame and saved as
// assets/<out>: frames left to right, top to bottom, on a clear background. A one-shot must end on nothing
// and a loop on its first frame; that closing frame is checked and left out of the sheet. An effect is
// enlarged with Scale2x, which turns its stair steps into single pixels, as many times as `doublings` says:
// it then matches the GM's sprite, whose pixels are single.
// The numbers printed (frame size, count, columns, fps) are the constants of the "pixel art" block in ui.html.
// A new sheet also needs its name in ASSETS (l2axis_control.pyw), or the panel will not serve it.
import { copyFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url)), PANEL = resolve(HERE, "../..");
if (!process.argv[2]) {
  console.error("usage: node tools/pixelart/render.mjs <pixelfx checkout>");
  process.exit(1);
}
const FX = resolve(process.argv[2]);
const core = await import(pathToFileURL(join(FX, "src/core/index.js")));
const { encodePNG } = await import(pathToFileURL(join(FX, "tools/lib/png.mjs")));

/** Scale2x (EPX): every pixel becomes 2 x 2, and a corner takes its two neighbours' color when they agree. */
function scale2x(src, w, h) {
  const s = new Uint32Array(src.buffer, src.byteOffset, w * h), d = new Uint32Array(w * h * 4);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const P = s[y * w + x], A = y ? s[(y - 1) * w + x] : P, D = y < h - 1 ? s[(y + 1) * w + x] : P, C = x ? s[y * w + x - 1] : P, B = x < w - 1 ? s[y * w + x + 1] : P;
      const o = y * 2 * w * 2 + x * 2;
      d[o] = C === A && C !== D && A !== B ? A : P;
      d[o + 1] = A === B && A !== C && B !== D ? B : P;
      d[o + w * 2] = D === C && D !== B && C !== A ? C : P;
      d[o + w * 2 + 1] = B === D && B !== A && D !== C ? D : P;
    }
  return new Uint8ClampedArray(d.buffer);
}

// fade: rows at the bottom over which the glow dies out, so it never ends in a hard line over the panel
const SHEETS = [{ file: "hydro-blast.js", out: "fx_hydro.png", cols: 4, fade: 8, doublings: 2 }];

for (const s of SHEETS) {
  const dst = join(FX, "src/fx/water", s.file);
  copyFileSync(join(HERE, s.file), dst);
  const mod = await import(pathToFileURL(dst) + "?t=" + Date.now());
  const [W, H] = mod.meta.size, [OX, OY] = mod.meta.origin, fps = mod.meta.fps;
  const n = Math.round(mod.meta.duration * fps), rows = Math.ceil(n / s.cols);
  const frame = core.createFrame(W, H), inst = core.createFx(mod, { x: OX, y: OY });
  const K = 2 ** (s.doublings || 0), SW = s.cols * W * K;
  const sheet = new Uint8ClampedArray(SW * rows * H * K * 4), one = new Uint8ClampedArray(W * H * 4);
  let first = null, last = null;
  for (let i = 0; i <= n; i++) {
    if (i > 0) inst.update(1 / fps);
    core.clearFrame(frame);
    inst.draw(frame);
    for (let y = H - s.fade; y < H; y++)
      for (let x = 0; x < W; x++) {
        const j = y * W + x, l = frame.light[j], u = (H - y - 0.5) / s.fade, k = u * u * (3 - 2 * u);
        if (l & 0xffffff) frame.light[j] = ((l & 0xff000000) | Math.round((l & 255) * k) | (Math.round(((l >>> 8) & 255) * k) << 8) | (Math.round(((l >>> 16) & 255) * k) << 16)) >>> 0;
      }
    // solid pixels keep their palette color: the glow only shows around them
    for (let j = 0; j < W * H; j++) if (frame.color[j] >>> 24 === 255) frame.light[j] = 0;
    core.composite(frame, one, null);
    if (i === 0) first = one.slice();
    if (i === n) {
      // the UI shows frame 0 again after the last one: a one-shot must end on nothing, and the last frame of a
      // loop must already be its first one (the picture at rest)
      if (mod.meta.loop ? !last.every((v, j) => v === first[j]) : one.some((v, j) => j % 4 === 3 && v)) throw new Error(`${s.file}: the closing frame does not match`);
      break;
    }
    last = one.slice();
    let big = one;
    for (let k = 1; k < K; k *= 2) big = scale2x(big, W * k, H * k);
    const x0 = (i % s.cols) * W * K, y0 = Math.floor(i / s.cols) * H * K;
    for (let y = 0; y < H * K; y++) sheet.set(big.subarray(y * W * K * 4, (y + 1) * W * K * 4), ((y0 + y) * SW + x0) * 4);
  }
  writeFileSync(join(PANEL, "assets", s.out), encodePNG(SW, rows * H * K, sheet));
  console.log(`${s.out}: frame ${W * K}x${H * K}, ${n} frames, ${s.cols} columns, ${fps} fps, origin ${OX * K},${OY * K}`);
}

// the static sprites and the compass
const sprites = await import(pathToFileURL(join(HERE, "sprites.mjs")));
{
  const a = sprites.drawAtlas();
  writeFileSync(join(PANEL, "assets", "px_sprites.png"), encodePNG(a.w, a.h, new Uint8Array(a.px.buffer)));
  console.log(`px_sprites.png: ${a.w}x${a.h}, cells of ${sprites.CELL}, wave ${JSON.stringify(sprites.WAVE)}`);
}
