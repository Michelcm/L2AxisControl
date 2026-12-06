// Bakes the panel's pixel art effects into sprite sheets under assets/.
//
// The effects are written for pixelfx (https://github.com/patch-gg/pixelfx, MIT), which is not part of this
// repository. Clone it anywhere and run, from the panel's folder:
//
//   node tools/pixelart/render.mjs <path to the pixelfx checkout>
//
// Each effect file here is copied into the checkout (src/fx/water/), drawn frame by frame and saved as
// assets/<out>: frames left to right, top to bottom, on a clear background, without the last (empty) frame.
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

// fade: rows at the bottom over which the glow dies out, so it never ends in a hard line over the panel
const SHEETS = [{ file: "hydro-blast.js", out: "fx_hydro.png", cols: 4, fade: 8 }];

for (const s of SHEETS) {
  const dst = join(FX, "src/fx/water", s.file);
  copyFileSync(join(HERE, s.file), dst);
  const mod = await import(pathToFileURL(dst) + "?t=" + Date.now());
  const [W, H] = mod.meta.size, [OX, OY] = mod.meta.origin, fps = mod.meta.fps;
  const n = Math.round(mod.meta.duration * fps), rows = Math.ceil(n / s.cols);
  const frame = core.createFrame(W, H), inst = core.createFx(mod, { x: OX, y: OY });
  const sheet = new Uint8ClampedArray(s.cols * W * rows * H * 4), one = new Uint8ClampedArray(W * H * 4);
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
    if (i === n) {
      // a one-shot must end on nothing: the UI clears the canvas after the last frame
      if (one.some((v, j) => j % 4 === 3 && v)) throw new Error(`${s.file}: the frame at t = duration is not empty`);
      break;
    }
    const x0 = (i % s.cols) * W, y0 = Math.floor(i / s.cols) * H;
    for (let y = 0; y < H; y++) sheet.set(one.subarray(y * W * 4, (y + 1) * W * 4), ((y0 + y) * s.cols * W + x0) * 4);
  }
  writeFileSync(join(PANEL, "assets", s.out), encodePNG(s.cols * W, rows * H, sheet));
  console.log(`${s.out}: frame ${W}x${H}, ${n} frames, ${s.cols} columns, ${fps} fps, origin ${OX},${OY}`);
}
