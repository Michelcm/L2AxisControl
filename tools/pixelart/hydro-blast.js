// Hydro blast: a cast for a 30 px title bar, drawn on a 2 px grid and smoothed to single pixels when baked. Motes gather into a ball of water that
// winds back, launches right as a twisting bolt shedding spray, and bursts into a crown of droplets that rain
// onto the floor line. With `orb` a small ball rests where it forms: the cast starts from it and ends with it
// gathered again, so the first frame is also the picture at rest. The origin is where the ball forms; every
// frame is a function of t on a 1/30 s grid.
import { fit, burst, stream, fly, flyV, seg, clamp, smooth, ease, lerp, noise, TAU, WHITE } from "../../core/index.js";

export const meta = {
  name: "Hydro blast",
  desc: "Motes gather into a ball of water that winds back, launches right as a twisting bolt shedding spray, and bursts into a crown of droplets that rain onto the floor line.",
  tags: ["water", "projectile", "cast", "blast", "directional", "ui"],
  size: [160, 36],
  origin: [22, 14],
  duration: 1.5,
  loop: true, // the last frame hands over to the first: the ball at rest (or nothing, without `orb`)
  fps: 30,
  bg: "dark",
  options: {
    palette: ["#16163c", "#232a7e", "#276ac7", "#5ebfdf", "#a5e6e1", "#e5f6ef"],
    gold: ["#6a5c3e", "#c9a55a", "#f0cf7e"],
    reach: 96, // px from the ball to the burst
    floor: 11, // the line the droplets land on (the bar's bottom hairline)
    top: -4, // nothing is drawn above this past the caster (the window ends there)
    sink: 2.5, // the bolt sinks this much on its way, so the burst has room under the top edge
    orb: true, // a small ball of water rests at the origin between casts
    seed: 5,
  },
};

const F = 1 / 30;
const F_REL = 13; // the release frame
const N_FLY = 9; // frames the bolt is in the air
const F_HIT = F_REL + N_FLY + 1; // two frozen frames of impact
const F_OUT = F_HIT + 2; // the crown falls from here
const F_BACK = 36; // the ball gathers again (with `orb`)
const REST = 1.9; // the resting ball's radius
const G = 260;

// the bolt's nose: fast off the hand, slowing into the burst
const reachAt = (u) => 0.6 * u + 0.4 * (2 * u - u * u);

/** A droplet: a bright head with a short darker tail along its motion; s 2 is a shaded 2 x 2. */
function drop(p, x, y, vx, vy, s, C, a = 1) {
  const sp = Math.hypot(vx, vy) || 1, n = Math.min(2, Math.floor(sp / 55));
  for (let i = n; i >= 1; i--) p.dot(x - (vx / sp) * i, y - (vy / sp) * i, i > 1 ? C[2] : C[3], a);
  if (s >= 2) {
    const X = Math.floor(x), Y = Math.floor(y);
    p.dot(X, Y, WHITE, a);
    p.dot(X + 1, Y, C[5], a);
    p.dot(X, Y + 1, C[4], a);
    p.dot(X + 1, Y + 1, C[3], a);
  } else p.dot(x, y, sp > 80 ? C[5] : C[4], a);
}

/** The ball of water: lit from the upper left, a dark underside, a current turning inside, one white glint. */
function ball(p, cx, cy, r, sx, sy, t, C) {
  if (r < 0.6) return;
  p.shade(cx - r * sx - 1, cy - r * sy - 1, cx + r * sx + 1, cy + r * sy + 1, (x, y) => {
    const dx = (x - cx) / sx, dy = (y - cy) / sy, d = Math.hypot(dx, dy);
    if (d > r) return 0;
    const n = (dx * -0.62 + dy * -0.78) / r, e = d / r;
    const v = 0.48 + 0.44 * n - 0.16 * e * e * e + 0.09 * Math.sin(Math.atan2(dy, dx) * 2 + t * 16 + e * 2);
    return C[clamp(Math.floor(v * 5) + 1, 1, 5)];
  });
  if (r >= 2.2) p.px(cx - r * 0.42 * sx, cy - r * 0.46 * sy, WHITE);
}

/** The ball at rest: 4 x 4, lit from the upper left like the big one. */
function resting(p, C) {
  const rows = [[0, C[4], C[3], 0], [C[4], WHITE, C[3], C[2]], [C[3], C[3], C[2], C[1]], [0, C[2], C[1], 0]];
  rows.forEach((row, j) => row.forEach((c, i) => c && p.px(i - 2, j - 2, c)));
  p.glow(0, 0, 5, C[3], 0.3);
}

export function draw(p, t, o) {
  const C = fit(o.palette, 6), GO = fit(o.gold, 3), S = o.seed, R = o.reach, FLOOR = o.floor, TOP = o.top;
  const f = Math.floor(t * 30 + 1e-4);
  // the burst's height, how flat its tongues must be and how fast a droplet may rise to stay under the top edge
  const BY = o.sink, SQ = Math.min(0.6, (BY - TOP - 1) / 12.5), VUP = Math.sqrt(2 * G * Math.max(0.5, BY - TOP - 2));

  // ---------------------------------------------------------------- 1. gather: motes run in, the ball swells
  if (f < F_REL) {
    burst(14, S, (r, i) => {
      // half from the bar to the right, half from over the caster on the left
      const right = i % 2 === 0;
      const x0 = right ? r.range(7, 22) : r.range(-16, -5), y0 = right ? Math.max(TOP + 1, r.range(-6, 6) * (r.chance(0.5) ? 1 : 0.4)) : r.range(-11, 7);
      const d = r.range(0, 0.19), u = seg(t, d, d + 0.2), gold = i % 3 !== 0;
      if (u <= 0 || u >= 1) return;
      const at = (v) => [lerp(x0, 0, v * v), lerp(y0, 0, v * v)];
      const [x, y] = at(u), [xt, yt] = at(Math.max(0, u - 0.16));
      p.line(xt, yt, x, y, gold ? GO[1] : C[3]);
      p.px(x, y, gold ? GO[2] : C[5]);
      p.light(x, y, gold ? GO[1] : C[3], 0.55);
    });
    const grow = ease.outBack(seg(t, 2 * F, 9 * F)), back = seg(t, 10 * F, F_REL * F) ** 2;
    const r0 = o.orb ? REST : 0, r = r0 + (3.6 - r0) * grow, cx = -1.6 * back, sx = 1 - 0.18 * back, sy = 1 + 0.14 * back;
    if (o.orb && grow <= 0) return resting(p, C);
    ball(p, cx, 0, r, sx, sy, t, C);
    p.glow(cx, 0, 5 + r * 3.2, C[3], 0.15 * r);
    p.glow(cx, 0, 2 + r * 1.2, C[5], 0.1 * r);
    return;
  }

  // ---------------------------------------------------------------- 2. the release frame and the recoil
  const tr = t - F_REL * F;
  if (f === F_REL) {
    // one bright frame: the ball smeared forward, a cross of light
    p.ellipse(6, 0, 10, 3.4, C[3]);
    p.ellipse(5.5, 0, 8.6, 2.5, C[5]);
    p.ellipse(5, 0, 7, 1.5, WHITE);
    p.line(-4, 0, 20, 0, WHITE);
    p.line(0, Math.max(TOP, -5), 0, 5, C[5]);
    p.line(1, -3, 1, 3, WHITE);
    p.glow(2, 0, 22, C[3], 0.9);
    p.glow(2, 0, 9, WHITE, 0.6);
    return;
  }
  // spray thrown back over the caster
  burst(8, S + 1, (r) => {
    const life = r.range(0.3, 0.55), age = tr - F;
    if (age < 0 || age > life) return;
    const vx = -r.range(15, 70), vy = r.range(-60, 20);
    const [x, y] = fly(-1, r.range(-2, 2), vx, vy, age, G, 1.5);
    if (y > FLOOR + 1 || x < -17) return; // the page ends there
    const [wx, wy] = flyV(vx, vy, age, G, 1.5);
    drop(p, x, y, wx, wy, 1, C, 1 - smooth(0.6, 1, age / life));
  });
  p.glow(0, 0, 12, C[3], 0.5 * (1 - seg(tr, 0, 7 * F)) ** 2);

  // ---------------------------------------------------------------- 3. the bolt
  if (f < F_HIT) {
    const uf = clamp(tr / (N_FLY * F)), hx = R * reachAt(uf), nose = hx + 3, YB = Math.round(BY * uf * uf);
    const L = Math.min(lerp(11, 22, smooth(0.05, 0.45, uf)), nose + 1), HR = 3.2;
    for (let X = Math.floor(nose - L); X <= Math.ceil(nose); X++) {
      const s = nose - (X + 0.5);
      if (s < 0 || s > L) continue;
      const k = clamp((s - HR) / (L - HR));
      const w = s < HR ? Math.sqrt(Math.max(0, HR * HR - (HR - s) ** 2)) : HR * Math.pow(1 - k, 0.8);
      // scallops run back along the edges, the upper and lower ones out of step: it reads as a twist
      const sc = s > 4 ? Math.sin(s * 0.95 - t * 42) * Math.min(1, (s - 4) / 3) : 0;
      const up = w * (1 + 0.25 * sc), dn = w * (1 - 0.25 * sc);
      // the end of the tail tears into chunks
      if (k > 0.72 && noise(X * 0.6 - t * 30, S + 2) < -0.5 + 2.2 * (k - 0.72)) continue;
      for (let Y = Math.floor(-up); Y <= Math.ceil(dn); Y++) {
        const y = Y + 0.5, q = y / Math.max(0.6, y < 0 ? up : dn), aq = Math.abs(q);
        if (aq > 1) continue;
        let lvl;
        if (s < 2.7 && aq < 0.64) lvl = 6;
        else if (aq > 0.72 || w < 1.2) lvl = q > 0 ? 1 : 2;
        else if (aq > 0.4) lvl = 3;
        else lvl = k < 0.45 ? 5 : 4;
        // darker bands wind round the body
        if (lvl >= 3 && lvl <= 5 && s > 3.4 && Math.sin(s * 0.9 + q * 2.4 - t * 42) > 0.5) lvl--;
        p.px(X, Y + YB, lvl === 6 ? WHITE : C[lvl]);
      }
    }
    // the bow wave pushed ahead of the nose
    if (uf > 0.15) for (let a = -3; a <= 3; a++) p.px(nose + 2 - a * a * 0.26, a * 1.3 + YB, Math.abs(a) < 2 ? C[4] : C[3]);
    p.glow(hx, YB, 11, C[3], 0.55);
    p.glowLine(hx - L, YB, hx, YB, 6, C[2], 0.3);
  }
  // spray shed along the way
  stream(t, (F_REL + 1) * F, (F_REL + N_FLY) * F, 60, S + 2, (g) => g.range(0.18, 0.36), (age, life, r) => {
    const ub = clamp((t - age - F_REL * F) / (N_FLY * F)), x0 = R * reachAt(ub) - r.range(2, 9), vx = r.range(-30, 60), vy = r.range(-1, 1) * 50;
    const [x, y] = fly(x0, r.range(-2.5, 2.5) + BY * ub * ub, vx, vy, age, G, 3);
    if (y > FLOOR || y < TOP) return;
    const k = age / life;
    p.dot(x, y, k < 0.35 ? C[5] : k < 0.7 ? C[4] : C[3], 1 - smooth(0.55, 1, k));
    p.light(x, y, C[3], 0.3 * (1 - k));
  });
  if (f < F_HIT) return;

  // ---------------------------------------------------------------- 4. impact: two frozen frames
  if (f < F_OUT) {
    if (f === F_HIT) {
      p.ellipse(R, BY, 12, 2.6, C[4]);
      p.ellipse(R, BY, 9, 1.6, C[5]);
      p.circle(R, BY, 5.6, WHITE);
      p.line(R - 16, BY, R + 16, BY, WHITE);
    } else {
      p.circle(R, BY, 6.2, C[3]);
      p.circle(R, BY, 5.4, C[5]);
      p.circle(R - 0.4, BY - 0.4, 3.8, WHITE);
    }
    p.glow(R, BY, 26, C[3], f === F_HIT ? 1 : 0.75);
    p.glow(R, BY, 10, WHITE, f === F_HIT ? 0.7 : 0.4);
    if (f === F_HIT) return;
  }

  // ---------------------------------------------------------------- 5. the crown opens and falls
  const th = Math.max(0, t - F_OUT * F), tc = t - (F_HIT + 1) * F;
  // mist hanging where it burst
  burst(3, S + 6, (r) => {
    const life = r.range(0.4, 0.55), k = th / life;
    if (k >= 1 || th <= 0) return;
    const x = R + r.range(-6, 8) + th * r.range(4, 14), y = BY + r.range(-2, 2) - th * r.range(1, 4);
    const a = r.range(0.1, 0.16) * Math.min(1, k / 0.1) * (1 - k) ** 1.5;
    p.disc(x, y, r.range(3, 4.5) + k * r.range(3, 5), C[4], (d) => a * (1 - d * d));
  });
  // the ball of the impact collapses while the crown opens
  const kc = seg(tc, 0, 0.12);
  if (f >= F_OUT && kc < 1) {
    p.circle(R, BY, 5.2 * (1 - kc) ** 0.8, C[4]);
    p.circle(R - 0.3, BY - 0.3, 3.9 * (1 - kc) ** 0.8, WHITE);
  }
  // tongues of water thrown out of the burst, before they break into droplets
  burst(9, S + 8, (r, i) => {
    const k = seg(tc, 0, 0.15);
    if (k >= 1 || f < F_OUT) return; // not over the frozen impact frame
    const a = (i / 9) * TAU + r.range(-0.22, 0.22), len = (4 + 7 * ease.outCubic(k)) * r.range(0.7, 1.1), l0 = 2.5 + 5 * k;
    const cx = Math.cos(a), cy = Math.sin(a) * SQ, fade = 1 - smooth(0.55, 1, k);
    p.line(R + cx * l0, BY + cy * l0, R + cx * len, BY + cy * len, (u) => (u > 0.7 ? WHITE : u > 0.35 ? C[5] : C[4]), fade);
    if (k < 0.6) p.line(R + cx * l0 - cy, BY + cy * l0 + cx * SQ, R + cx * (len - 2) - cy, BY + cy * (len - 2) + cx * SQ, C[3], fade);
  });
  // foam breaking up
  burst(6, S + 4, (r) => {
    const life = r.range(0.2, 0.4), k = th / life;
    if (k >= 1 || th <= 0) return;
    const a = r.range(0, TAU), sp = r.range(14, 46), fl = (1 - Math.exp(-5 * th)) / 5;
    const x = R + Math.cos(a) * sp * fl, y = BY + Math.sin(a) * sp * fl * SQ, rad = r.range(1.6, 3) * (1 - k * 0.7), fade = 1 - smooth(0.45, 1, k);
    p.circle(x + rad * 0.15, y + rad * 0.2, rad, C[3], fade);
    p.circle(x, y, rad * 0.8, C[5], fade);
    if (rad > 1.5) p.circle(x - rad * 0.3, y - rad * 0.3, rad * 0.42, WHITE, fade);
  });
  // the droplets: out and up, then down onto the floor line with a tiny hop
  burst(20, S + 5, (r) => {
    const dir = r.chance(0.6) ? 1 : -1, a = r.range(-1.15, 0.3), sp = r.range(45, 125);
    const vx = dir * Math.cos(a) * sp * r.range(0.7, 1), vy = Math.max(-VUP, Math.sin(a) * sp * 0.55), y0 = BY + r.range(-1.5, 1.5), s = r.chance(0.4) ? 2 : 1;
    if (th <= 0) return;
    let tl = 0;
    while (tl < 1.2 && fly(R, y0, vx, vy, tl, G, 1.6)[1] < FLOOR - 0.5) tl += 1 / 120;
    if (th > 0.56) return; // everything is down before the loop closes
    if (th < tl) {
      const [x, y] = fly(R, y0, vx, vy, th, G, 1.6), [wx, wy] = flyV(vx, vy, th, G, 1.6);
      drop(p, x, y, wx, wy, s, C, 1 - smooth(0.42, 0.56, th));
      p.light(x, y, C[3], 0.3);
      return;
    }
    const k = (th - tl) / 0.14, xl = fly(R, y0, vx, vy, tl, G, 1.6)[0];
    if (k >= 1) return;
    if (k < 0.5) p.px(xl, FLOOR - 0.5, C[5]);
    const h = Math.sin(k * Math.PI) * (s > 1 ? 2.4 : 1.5), w = 1 + k * (s > 1 ? 3 : 2);
    p.dot(xl - w, FLOOR - 0.5 - h, C[4], 1 - k * 0.6);
    p.dot(xl + w, FLOOR - 0.5 - h, C[4], 1 - k * 0.6);
    p.light(xl, FLOOR - 1, C[3], 0.4 * (1 - k));
  });
  // a few gold glints left in the air
  burst(3, S + 7, (r) => {
    const t0 = r.range(0.1, 0.36), k = (th - t0) / 0.2;
    if (k <= 0 || k >= 1) return;
    const x = Math.round(R + r.range(-15, 18)), y = Math.round(BY + r.range(-5, 6)), big = k > 0.25 && k < 0.7;
    p.px(x, y, GO[2]);
    if (big) for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) p.px(x + dx, y + dy, GO[1]);
    p.glow(x, y, 4, GO[1], big ? 0.5 : 0.25);
  });
  p.glow(R, BY, 24, C[3], 0.7 * (1 - seg(tc, 0, 0.25)) ** 2);
  p.glow(R, BY, 12, C[2], 0.3 * (1 - seg(tc, 0, 0.55)));

  // ---------------------------------------------------------------- 6. the ball gathers again
  if (o.orb && f >= F_BACK) {
    burst(3, S + 9, (r, i) => {
      const t0 = F_BACK * F + i * 0.03, u = seg(t, t0, t0 + 0.15);
      if (u <= 0 || u >= 1) return;
      const x = lerp(r.range(6, 13), 0, u * u), y = lerp(r.range(Math.max(TOP + 1, -5), 5), 0, u * u);
      p.px(x, y, C[4]);
      p.light(x, y, C[3], 0.4);
    });
    const k = seg(t, (F_BACK + 1) * F, (F_BACK + 6) * F);
    if (k >= 1) return resting(p, C);
    ball(p, 0, 0, REST * ease.outBack(k), 1, 1, 0, C);
    p.glow(0, 0, 5, C[3], 0.3 * k);
  }
}
