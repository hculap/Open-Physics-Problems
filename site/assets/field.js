/* field.js: the landing hero's decorative background ("ink in a field", docs/BUILD_BRIEF.md
   section 7) and the agent line's copy control. One dependency-free Canvas 2D script, loaded
   with `defer`; it fetches nothing and the page is complete without it.

   Physics, in CSS pixels and seconds, with a fixed timestep:
   - 2 to 4 slow, invisible masses. Acceleration GM/r^2 towards each mass outside a softening
     radius (linear inside it). A particle that reaches a mass's core is captured.
   - A faint coordinate grid seen through each mass as through a point lens: a grid point at
     distance b is drawn at the primary image radius (b + sqrt(b^2 + 4 E^2)) / 2, so lines bend
     around the mass. The deflection is tapered to zero far from every mass. Lines are sampled
     more finely near a mass, and a grid point closer than LENS_IN Einstein radii fades out, so
     the drawn displacement stays bounded and no line creases where it would wrap the ring.
   - Pair events: a point away from the canvas edges splits into two charged tracks that curl in
     opposite directions in a uniform magnetic field, lose energy, fade in and fade out (bubble
     chamber).
   - Ripples: circular wave packets whose radius grows and amplitude decays; where they overlap
     the drawn field is their signed sum.
   - The pointer is one more mass; a click or tap sends a ripple.

   Variants: ?bg=orbits | tracks | lensing. Deterministic mode: ?seed=<n>&freeze=<steps>.
   prefers-reduced-motion gives one still, seeded frame. A calm zone around the hero text
   ([data-calm]) is never drawn into; the field fades out smoothly towards it, and a box close to
   the canvas top extends the zone up to the top. window.OPPField exposes the same functions the renderer
   uses, for the tests (tests/landing, tools/dev/shoot.py). */
(function () {
  "use strict";

  var TAU = 2 * Math.PI;
  var DT = 1 / 60;           // s per step
  var TRAIL = 32;            // trail samples per particle
  var EVERY = 3;             // steps between trail samples
  var TRAIL_STEPS = TRAIL * EVERY;
  var PAD = 24;              // CSS px around each calm box with nothing drawn
  var FADE = 72;             // CSS px over which the field fades in beyond PAD
  var SUB = 3;               // CSS px: longest piece drawn inside the fade
  var BANDS = 16;            // alpha levels per layer (one path each)
  var WARMUP = 240;          // steps run before the first live frame
  var STILL_STEPS = 420;     // steps behind the reduced-motion still frame
  var STILL_SEED = 1;
  var MAX_FREEZE = 20000;
  var DEFAULT_VARIANT = "tracks";   // the design critic's first choice (docs/build/evidence/landing/critic.yaml)

  var VARIANTS = {
    orbits: { area: 9000, orbit: 0.62, gm: [1.5e5, 2.8e5], core: 5, soft: 10, lens: 20, grid: 52,
              gridA: 0.075, trailA: 0.5, headA: 0.78, pair: 8, pairB: 1.1, B: 0, charge: 0, drag: 0,
              ripple: 0, rippleA: 0.3 },
    tracks: { area: 11000, orbit: 0.22, gm: [0.9e5, 1.6e5], core: 5, soft: 10, lens: 14, grid: 64,
              gridA: 0.05, trailA: 0.58, headA: 0.8, pair: 5.2, pairB: 1.2, B: 0.42, charge: 0.85,
              drag: 0.045, ripple: 0, rippleA: 0.28 },
    lensing: { area: 15000, orbit: 0.5, gm: [1.8e5, 3.2e5], core: 5, soft: 10, lens: 34, grid: 34,
               gridA: 0.12, trailA: 0.42, headA: 0.72, pair: 11, pairB: 1.1, B: 0, charge: 0, drag: 0,
               ripple: 6.5, rippleA: 0.38 }
  };

  // Ripple wave packet: speed, wavenumber, envelope width, amplitude decay time.
  var RIP_C = 62, RIP_K = TAU / 26, RIP_W = 22, RIP_TAU = 3.2, RIP_CELL = 8;
  // Pair tracks: speed gain and bounds (CSS px/s at scale 1), opening angle, drag, lifetime,
  // fade-in time, steps per recorded point, peak alpha, retry delay after a failed event (s).
  var PAIR_GAIN = 1.5, PAIR_VMIN = 30, PAIR_VMAX = 75, PAIR_OPEN = 0.35, PAIR_DRAG = 0.35, PAIR_LIFE = 4;
  var PAIR_IN = 0.6, PAIR_EVERY = 2, PAIR_A = 0.6, PAIR_RETRY = 0.5;
  // Lens sampling: step = distance to the nearest mass / LENS_STEP (at least LENS_MIN px); grid
  // points fade out between LENS_OUT and LENS_IN Einstein radii from a mass.
  var LENS_STEP = 10, LENS_MIN = 1.5, LENS_OUT = 1.6, LENS_IN = 0.8;

  function rng(seed) {   // mulberry32
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = Math.imul(a ^ (a >>> 15), a | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function trailAlpha(ageSteps) {
    if (ageSteps <= 0) return 1;
    var u = 1 - ageSteps / TRAIL_STEPS;
    return u > 0 ? Math.pow(u, 1.6) : 0;
  }

  function smooth(u) { return u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u); }

  // A pair track fades in over PAIR_IN, then out to zero at PAIR_LIFE: one rise, one fall.
  function trackAlpha(age) {
    var u = 1 - age / PAIR_LIFE;
    return u > 0 ? Math.pow(u, 1.3) * smooth(age / PAIR_IN) : 0;
  }

  // Calm factor: 0 inside a calm box grown by PAD, rising smoothly to 1 over FADE beyond it.
  function calmAt(calm, x, y) {
    var f = 1;
    for (var i = 0; i < calm.length; i++) {
      var c = calm[i];
      var dx = c[0] - x > x - c[2] ? c[0] - x : x - c[2];
      var dy = c[1] - y > y - c[3] ? c[1] - y : y - c[3];
      if (dx < 0) dx = 0;
      if (dy < 0) dy = 0;
      if (dx > PAD + FADE || dy > PAD + FADE) continue;
      var d = Math.sqrt(dx * dx + dy * dy) - PAD;
      if (d <= 0) return 0;
      if (d < FADE) {
        var u = smooth(d / FADE);
        if (u < f) f = u;
      }
    }
    return f;
  }

  // The calm zone from the hero's text boxes, stacked top to bottom, without notches:
  // - a box between two wider ones (above and below) widens to the narrower of them, and the
  //   vertical gap between two boxes is filled to the narrower of the pair, so the field never
  //   reaches back in between lines of text;
  // - a box whose zone would end less than PAD + FADE below the canvas top reaches up past the
  //   top instead, leaving no thin, ragged strip of field above the text.
  function calmZone(boxes) {
    var b = [], out = [], i, j;
    for (i = 0; i < boxes.length; i++) b.push(boxes[i].slice(0, 4));
    b.sort(function (p, q) { return p[1] - q[1]; });
    var L = b.map(function (c) { return c[0]; }), R = b.map(function (c) { return c[2]; });
    for (i = 1; i < b.length - 1; i++) {
      var la = Infinity, lb = Infinity, ra = -Infinity, rb = -Infinity;
      for (j = 0; j < i; j++) { if (L[j] < la) la = L[j]; if (R[j] > ra) ra = R[j]; }
      for (j = i + 1; j < b.length; j++) { if (L[j] < lb) lb = L[j]; if (R[j] > rb) rb = R[j]; }
      b[i][0] = Math.min(b[i][0], Math.max(la, lb));
      b[i][2] = Math.max(b[i][2], Math.min(ra, rb));
    }
    for (i = 0; i < b.length; i++) {
      out.push(b[i]);
      if (i + 1 < b.length && b[i + 1][1] > b[i][3]) {
        out.push([Math.max(b[i][0], b[i + 1][0]), b[i][3], Math.min(b[i][2], b[i + 1][2]), b[i + 1][1]]);
      }
    }
    for (i = 0; i < out.length; i++) {
      if (out[i][1] - PAD - FADE < PAD + FADE) out[i] = [out[i][0], -(PAD + FADE), out[i][2], out[i][3]];
    }
    return out;
  }

  function create(opt) {
    var V = Object.prototype.hasOwnProperty.call(VARIANTS, opt.variant) ? VARIANTS[opt.variant] : VARIANTS[DEFAULT_VARIANT];
    var W = opt.w, H = opt.h, calm = calmZone(opt.calm || []);
    var R = rng(opt.seed);
    var s = Math.min(Math.max(Math.min(W, H) / 700, 0.5), 1.2);   // size scale
    var sim = {
      variant: opt.variant in VARIANTS ? opt.variant : DEFAULT_VARIANT, seed: opt.seed,
      w: W, h: H, calm: calm, t: 0, n: 0, nextId: 1, params: V, scale: s,
      masses: [], particles: [], tracks: [], ripples: [], pointer: null,
      captures: 0, pairs: 0, nextPair: 0, nextRipple: 0, removed: []
    };

    function rand(a, b) { return a + (b - a) * R(); }
    function free(x, y, margin) {    // distance from every calm box at least margin
      for (var i = 0; i < calm.length; i++) {
        var c = calm[i];
        if (x > c[0] - margin && x < c[2] + margin && y > c[1] - margin && y < c[3] + margin) return false;
      }
      return true;
    }

    // Masses: 2 to 4, anchored away from the calm zone and from each other, drifting slowly.
    var count = 2 + Math.floor(R() * 3);
    if (opt.masses) count = opt.masses.length;
    for (var m = 0; m < count; m++) {
      var ax = 0, ay = 0, ok = false;
      for (var tries = 0; tries < 400 && !ok; tries++) {
        ax = rand(0.08, 0.92) * W;
        ay = rand(0.14, 0.86) * H;
        var margin = tries < 200 ? 90 * s : 40 * s;
        ok = free(ax, ay, margin);
        for (var j = 0; ok && j < sim.masses.length; j++) {
          var o = sim.masses[j];
          if (Math.hypot(o.ax - ax, o.ay - ay) < (tries < 200 ? 0.24 : 0.12) * Math.max(W, H)) ok = false;
        }
      }
      var gm = rand(V.gm[0], V.gm[1]) * s * s * s;
      var mass = { ax: ax, ay: ay, gm: gm, Ax: rand(24, 60) * s, Ay: rand(18, 44) * s,
                   wx: TAU / rand(70, 140), wy: TAU / rand(80, 150), px: rand(0, TAU), py: rand(0, TAU),
                   spin: R() < 0.5 ? 1 : -1, x: ax, y: ay };
      if (opt.masses) {   // tests: fixed masses
        var f = opt.masses[m];
        mass.ax = mass.x = f.x; mass.ay = mass.y = f.y; mass.gm = f.gm; mass.Ax = mass.Ay = 0;
      }
      mass.E = V.lens * s * Math.sqrt(mass.gm / (s * s * s * 2.2e5));   // Einstein radius, CSS px
      sim.masses.push(mass);
    }
    sim.target = opt.particles != null ? opt.particles : Math.round(W * H / V.area);

    function moveMasses() {
      for (var i = 0; i < sim.masses.length; i++) {
        var M = sim.masses[i];
        M.x = M.ax + M.Ax * Math.sin(M.wx * sim.t + M.px);
        M.y = M.ay + M.Ay * Math.sin(M.wy * sim.t + M.py);
      }
    }

    // Gravitational acceleration at (x, y): GM / r^2 towards each mass outside the softening
    // radius, GM r / soft^3 inside it. The pointer, when present, is one more mass.
    function accel(x, y, out) {
      var axx = 0, ayy = 0, soft = V.soft * s;
      for (var i = 0; i <= sim.masses.length; i++) {
        var M = i < sim.masses.length ? sim.masses[i] : sim.pointer;
        if (!M) continue;
        var dx = M.x - x, dy = M.y - y, r2 = dx * dx + dy * dy, r = Math.sqrt(r2);
        if (r === 0) continue;
        var sf = M.soft || soft;
        var a = r > sf ? M.gm / r2 : M.gm * r / (sf * sf * sf);
        axx += a * dx / r;
        ayy += a * dy / r;
      }
      out[0] = axx;
      out[1] = ayy;
      return out;
    }

    function particle(x, y, vx, vy) {
      var q = 0;
      if (V.charge && R() < V.charge) q = R() < 0.5 ? 1 : -1;
      return { id: sim.nextId++, x: x, y: y, vx: vx, vy: vy, q: q, age: 0,
               tr: new Float32Array(TRAIL * 2), tn: 0, th: -1, last: sim.n };
    }

    function orbiter() {
      for (var tries = 0; tries < 40; tries++) {
        var M = sim.masses[Math.floor(R() * sim.masses.length)];
        var r = (46 + R() * 160) * s, th = R() * TAU;
        var x = M.x + r * Math.cos(th), y = M.y + r * Math.sin(th);
        if (x < 0 || y < 0 || x > W || y > H) continue;
        var v = Math.sqrt(M.gm / r) * rand(0.84, 1.12);
        var dir = R() < 0.82 ? M.spin : -M.spin;
        return particle(x, y, -Math.sin(th) * v * dir, Math.cos(th) * v * dir);
      }
      return null;
    }

    function drifter(inside) {
      var x, y, side = Math.floor(R() * 4);
      if (inside) { x = R() * W; y = R() * H; }
      else if (side === 0) { x = -12; y = R() * H; }
      else if (side === 1) { x = W + 12; y = R() * H; }
      else if (side === 2) { x = R() * W; y = -12; }
      else { x = R() * W; y = H + 12; }
      var tx = rand(0.2, 0.8) * W, ty = rand(0.2, 0.8) * H;
      var d = Math.hypot(tx - x, ty - y) || 1, v = rand(16, 44) * s;
      var th = inside ? R() * TAU : 0;
      return particle(x, y, inside ? Math.cos(th) * v : (tx - x) / d * v, inside ? Math.sin(th) * v : (ty - y) / d * v);
    }

    function spawn(initial) {
      var p = R() < (initial ? V.orbit : V.orbit * 0.45) ? orbiter() : null;
      return p || drifter(initial);
    }

    function addRipple(x, y, a) {
      sim.ripples.push({ x: x, y: y, t0: sim.t, a: a });
    }

    // Signed sum of every ripple's wave at (x, y).
    function rippleField(x, y) {
      var f = 0;
      for (var i = 0; i < sim.ripples.length; i++) f += rippleWave(sim.ripples[i], x, y);
      return f;
    }
    function rippleWave(rp, x, y) {
      var age = sim.t - rp.t0, r = RIP_C * age, d = Math.hypot(x - rp.x, y - rp.y) - r;
      if (d > 3 * RIP_W || d < -3 * RIP_W) return 0;
      return rippleAmp(rp) * Math.cos(RIP_K * d) * Math.exp(-d * d / (2 * RIP_W * RIP_W));
    }
    function rippleAmp(rp) {
      var age = sim.t - rp.t0;
      return rp.a * Math.exp(-age / RIP_TAU) / Math.sqrt(1 + RIP_C * age / 40);
    }

    // Grid point (x, y) seen through every mass as a point lens, tapered far from it. out[2] is
    // the point's drawn weight: 0 within LENS_IN Einstein radii of a mass, where the image wraps
    // the ring, rising smoothly to 1 at LENS_OUT, so the drawn displacement stays below about
    // 0.7 E and the drawn lines stay smooth.
    function lens(x, y, out) {
      var X = x, Y = y, f = 1;
      for (var i = 0; i < sim.masses.length; i++) {
        var M = sim.masses[i], dx = x - M.x, dy = y - M.y, b = Math.sqrt(dx * dx + dy * dy);
        var E = M.E, w = smooth((b / E - LENS_IN) / (LENS_OUT - LENS_IN));
        if (w < f) f = w;
        if (b === 0) continue;
        var taper = b / (9 * E);
        if (taper > 3) continue;
        var shift = ((b + Math.sqrt(b * b + 4 * E * E)) / 2 - b) * Math.exp(-taper * taper);
        X += dx / b * shift;
        Y += dy / b * shift;
      }
      out[0] = X;
      out[1] = Y;
      out[2] = f;
      return out;
    }

    // Each track curls inside a circle of radius sp / pairB through its start, so it stays
    // within twice that radius of it: a point splits only that far from every canvas edge.
    function pairEvent() {
      var best = -1, sp = 0;
      for (var tries = 0; tries < 24 && best < 0; tries++) {
        var k = Math.floor(R() * sim.particles.length), p = sim.particles[k];
        if (!p || p.age <= 1) continue;
        var v = Math.min(Math.max(Math.hypot(p.vx, p.vy) * PAIR_GAIN, PAIR_VMIN * s), PAIR_VMAX * s);
        var reach = 2 * v / Math.abs(V.pairB) + 4;
        if (p.x > reach && p.y > reach && p.x < W - reach && p.y < H - reach && calmAt(calm, p.x, p.y) > 0.95) { best = k; sp = v; }
      }
      if (best < 0) return false;
      var p = sim.particles[best];
      var base = Math.atan2(p.vy, p.vx);
      sim.particles.splice(best, 1);
      sim.removed.push({ id: p.id, why: "pair", x: p.x, y: p.y, n: sim.n });
      for (var q = -1; q <= 1; q += 2) {
        var a = base + q * PAIR_OPEN;
        sim.tracks.push({ parent: p.id, q: q, x: p.x, y: p.y, x0: p.x, y0: p.y, vx: Math.cos(a) * sp,
                          vy: Math.sin(a) * sp, age: 0, pts: [p.x, p.y], born: sim.n });
      }
      sim.pairs++;
      return true;
    }

    var acc = [0, 0];
    function step() {
      sim.t += DT;
      sim.n++;
      moveMasses();
      var cores = V.core * s;
      for (var i = sim.particles.length - 1; i >= 0; i--) {
        var p = sim.particles[i];
        accel(p.x, p.y, acc);
        if (p.q && V.B) {   // uniform field: rotate the velocity, then lose energy
          var w = p.q * V.B * DT, c = Math.cos(w), sn = Math.sin(w), vx = p.vx;
          p.vx = (vx * c - p.vy * sn) * (1 - V.drag * DT);
          p.vy = (vx * sn + p.vy * c) * (1 - V.drag * DT);
        }
        p.vx += acc[0] * DT;
        p.vy += acc[1] * DT;
        p.x += p.vx * DT;
        p.y += p.vy * DT;
        p.age += DT;
        var gone = null;
        for (var j = 0; j < sim.masses.length; j++) {
          var M = sim.masses[j];
          if ((p.x - M.x) * (p.x - M.x) + (p.y - M.y) * (p.y - M.y) < cores * cores) { gone = "capture"; break; }
        }
        if (!gone && (p.x < -80 || p.y < -80 || p.x > W + 80 || p.y > H + 80)) gone = "exit";
        if (!gone && p.q && V.B && p.age > 2 && Math.hypot(p.vx, p.vy) < 5 * s) gone = "stopped";
        if (gone) {
          sim.removed.push({ id: p.id, why: gone, x: p.x, y: p.y, n: sim.n });
          if (gone === "capture") {
            sim.captures++;
            addRipple(M.x, M.y, 0.55);
          }
          var np = sim.particles.length <= sim.target ? spawn(false) : null;
          if (np) sim.particles[i] = np; else sim.particles.splice(i, 1);
          continue;
        }
        if (sim.n % EVERY === 0) {
          p.th = (p.th + 1) % TRAIL;
          p.tr[2 * p.th] = p.x;
          p.tr[2 * p.th + 1] = p.y;
          if (p.tn < TRAIL) p.tn++;
          p.last = sim.n;
        }
      }
      while (sim.particles.length < sim.target) sim.particles.push(spawn(false));
      if (sim.removed.length > 4096) sim.removed.splice(0, 2048);

      for (var k = sim.tracks.length - 1; k >= 0; k--) {
        var tk = sim.tracks[k];
        var wq = tk.q * V.pairB * DT, cq = Math.cos(wq), sq = Math.sin(wq), tvx = tk.vx;
        tk.vx = (tvx * cq - tk.vy * sq) * (1 - PAIR_DRAG * DT);
        tk.vy = (tvx * sq + tk.vy * cq) * (1 - PAIR_DRAG * DT);
        tk.x += tk.vx * DT;
        tk.y += tk.vy * DT;
        tk.age += DT;
        if ((sim.n - tk.born) % PAIR_EVERY === 0) tk.pts.push(tk.x, tk.y);
        if (tk.age >= PAIR_LIFE) sim.tracks.splice(k, 1);
      }
      if (sim.t >= sim.nextPair) {
        var made = sim.n > 1 && pairEvent();
        sim.nextPair = sim.t + (made || sim.n <= 1 ? V.pair * (0.4 - Math.log(1 - R() * 0.98) * 0.6) : PAIR_RETRY);
      }
      if (V.ripple && sim.t >= sim.nextRipple) {
        if (sim.n > 1) {
          var Mr = sim.masses[Math.floor(R() * sim.masses.length)];
          addRipple(Mr.x, Mr.y, 0.7);
        }
        sim.nextRipple = sim.t + V.ripple * rand(0.6, 1.4);
      }
      for (var r = sim.ripples.length - 1; r >= 0; r--) {
        if (rippleAmp(sim.ripples[r]) < 0.03) sim.ripples.splice(r, 1);
      }
    }

    function resize(target) {
      sim.target = target;
      if (sim.particles.length > target) sim.particles.length = target;
    }

    // ---- rendering ----------------------------------------------------------------------
    var ink = opt.ink || [14, 17, 22], energy = opt.energy || [255, 77, 46];
    var bands = [], stamp = null, stampW = 0, stampN = 0;
    function newBands() {
      for (var b = 0; b < BANDS; b++) bands[b] = new Path2D();
      penB = -1;
    }
    function bandOf(a) {
      var b = Math.floor(a * BANDS);
      return b >= BANDS ? BANDS - 1 : b;
    }
    function strokeBands(ctx, color, top) {
      for (var b = 0; b < BANDS; b++) {
        ctx.strokeStyle = "rgba(" + color + "," + (top * (b + 0.5) / BANDS).toFixed(4) + ")";
        ctx.stroke(bands[b]);
      }
    }
    function fillBands(ctx, color, top) {
      for (var b = 0; b < BANDS; b++) {
        ctx.fillStyle = "rgba(" + color + "," + (top * (b + 0.5) / BANDS).toFixed(4) + ")";
        ctx.fill(bands[b]);
      }
    }
    // One line piece into its alpha band. A piece that starts where the previous one in the same
    // band ended continues that polyline, so a line is one stroke until its alpha changes band.
    var penB = -1, penX = 0, penY = 0;
    function put(x1, y1, x2, y2, a) {
      if (a < 0.02) { penB = -1; return; }
      var b = bandOf(a), p = bands[b];
      if (b !== penB || x1 !== penX || y1 !== penY) p.moveTo(x1, y1);
      p.lineTo(x2, y2);
      penB = b; penX = x2; penY = y2;
    }
    // A segment from (x1, y1) to (x2, y2) with calm factors c1, c2 and alpha a1, a2 at its ends.
    // Inside the fade it is cut into pieces about SUB px long, each with the calm factor of its
    // own ends, so the field fades smoothly and no segment entering the fade is dropped. The cuts
    // fall on whole device pixels along the segment's major axis: a joint inside a pixel would
    // leave that pixel lighter than both pieces. A piece is drawn only when both its ends lie
    // outside the PAD zone (calm factor above 0); at most SUB px along its major axis, it is
    // shorter than 2 PAD and cannot reach a calm box. A segment wholly outside the fade is drawn
    // whole when it is at most FADE long, so it too stays PAD clear of every box.
    var dev = 1;   // device pixels per CSS px in the frame being drawn
    function seg(x1, y1, c1, x2, y2, c2, a1, a2) {
      var dx = x2 - x1, dy = y2 - y1, L = Math.sqrt(dx * dx + dy * dy), m1 = a1 * c1, m2 = a2 * c2;
      if ((c1 >= 1 && c2 >= 1 && L <= FADE) || L <= SUB) {
        put(x1, y1, x2, y2, m1 < m2 ? m1 : m2);
        return;
      }
      var major = Math.abs(dx) >= Math.abs(dy), u1 = (major ? x1 : y1) * dev, u2 = (major ? x2 : y2) * dev;
      var st = Math.max(1, Math.round(SUB * dev)), dir = u2 > u1 ? 1 : -1, px = x1, py = y1, pm = m1;
      for (var i = dir > 0 ? (Math.floor(u1 / st) + 1) * st : (Math.ceil(u1 / st) - 1) * st; dir > 0 ? i < u2 : i > u2; i += dir * st) {
        var f = (i - u1) / (u2 - u1), qx = x1 + dx * f, qy = y1 + dy * f;
        var qm = (a1 + (a2 - a1) * f) * calmAt(calm, qx, qy);
        put(px, py, qx, qy, pm < qm ? pm : qm);
        px = qx; py = qy; pm = qm;
      }
      put(px, py, x2, y2, pm < m2 ? pm : m2);
    }

    var lp = [0, 0, 1];
    function gridLine(x0, y0, ux, uy, len) {
      var t = -V.grid, px = 0, py = 0, pc = 0, pw = 0, first = true;
      while (t <= len + V.grid) {
        var x = x0 + ux * t, y = y0 + uy * t;
        lens(x, y, lp);
        var c = calmAt(calm, lp[0], lp[1]);
        if (!first) seg(px, py, pc, lp[0], lp[1], c, pw, lp[2]);
        first = false;
        px = lp[0]; py = lp[1]; pc = c; pw = lp[2];
        // Step with the bending: a lensed line curves on the scale of its distance to the mass,
        // so a LENS_STEP-th of that distance keeps it smooth (26 px far away).
        var step = 26;
        for (var i = 0; i < sim.masses.length; i++) {
          var M = sim.masses[i], d = Math.sqrt((x - M.x) * (x - M.x) + (y - M.y) * (y - M.y)) / LENS_STEP;
          if (d < step) step = d;
        }
        t += step < LENS_MIN ? LENS_MIN : step;
      }
    }

    function drawGrid(ctx) {
      newBands();
      var g = V.grid * s < 30 ? 30 : V.grid * s;
      var ox = (W % g) / 2, oy = (H % g) / 2;
      for (var x = ox - g; x <= W + g; x += g) gridLine(x, 0, 0, 1, H);
      for (var y = oy - g; y <= H + g; y += g) gridLine(0, y, 1, 0, W);
      strokeBands(ctx, ink, V.gridA);
    }

    function drawRipples(ctx) {
      if (!sim.ripples.length) return;
      newBands();
      var cw = Math.ceil(W / RIP_CELL) + 1, ch = Math.ceil(H / RIP_CELL) + 1, any = false;
      if (!stamp || stampW !== cw * ch) { stamp = new Uint32Array(cw * ch); stampW = cw * ch; }
      stampN = (stampN + 1) >>> 0;
      if (stampN === 0) { stamp.fill(0); stampN = 1; }
      for (var i = 0; i < sim.ripples.length; i++) {
        var rp = sim.ripples[i], r = RIP_C * (sim.t - rp.t0), out = r + 3 * RIP_W, inn = r - 3 * RIP_W;
        var i0 = Math.max(0, Math.floor((rp.x - out) / RIP_CELL)), i1 = Math.min(cw - 1, Math.ceil((rp.x + out) / RIP_CELL));
        var j0 = Math.max(0, Math.floor((rp.y - out) / RIP_CELL)), j1 = Math.min(ch - 1, Math.ceil((rp.y + out) / RIP_CELL));
        for (var jj = j0; jj <= j1; jj++) {
          for (var ii = i0; ii <= i1; ii++) {
            var x = ii * RIP_CELL, y = jj * RIP_CELL, d = Math.hypot(x - rp.x, y - rp.y);
            if (d > out || d < inn) continue;
            var key = jj * cw + ii;
            if (stamp[key] === stampN) continue;
            stamp[key] = stampN;
            var f = rippleField(x, y);
            if (f <= 0.06) continue;
            var a = (f > 1 ? 1 : f) * calmAt(calm, x, y);
            if (a < 0.03) continue;
            bands[bandOf(a)].rect(x - 0.5, y - 0.5, 1, 1);
            any = true;
          }
        }
      }
      if (any) fillBands(ctx, ink, V.rippleA);
    }

    function drawTrails(ctx) {
      newBands();
      var heads = new Path2D(), headsFaint = new Path2D(), hr = 0.8;
      for (var i = 0; i < sim.particles.length; i++) {
        var p = sim.particles[i], fade = p.age < 0.6 ? p.age / 0.6 : 1;
        var hx = p.x, hy = p.y, hc = calmAt(calm, hx, hy), since = sim.n - p.last;
        var px = hx, py = hy, pc = hc;
        for (var k = 0; k < p.tn; k++) {
          var idx = (p.th - k + TRAIL) % TRAIL, qx = p.tr[2 * idx], qy = p.tr[2 * idx + 1];
          var qc = calmAt(calm, qx, qy), a = trailAlpha(since + k * EVERY) * fade;
          if (a <= 0) break;
          seg(px, py, pc, qx, qy, qc, a, a);
          px = qx; py = qy; pc = qc;
        }
        if (hc > 0 && hx > -2 && hy > -2 && hx < W + 2 && hy < H + 2) {
          (hc * fade > 0.6 ? heads : headsFaint).rect(hx - hr, hy - hr, 2 * hr, 2 * hr);
        }
      }
      strokeBands(ctx, ink, V.trailA);
      ctx.fillStyle = "rgba(" + ink + "," + V.headA + ")";
      ctx.fill(heads);
      ctx.fillStyle = "rgba(" + ink + "," + (V.headA * 0.4).toFixed(3) + ")";
      ctx.fill(headsFaint);
    }

    function drawTracks(ctx) {
      if (!sim.tracks.length) return;
      newBands();
      for (var i = 0; i < sim.tracks.length; i++) {
        var tk = sim.tracks[i], a = trackAlpha(tk.age), pts = tk.pts;
        var px = pts[0], py = pts[1], pc = calmAt(calm, px, py);
        for (var k = 2; k < pts.length; k += 2) {
          var qc = calmAt(calm, pts[k], pts[k + 1]);
          seg(px, py, pc, pts[k], pts[k + 1], qc, a, a);
          px = pts[k]; py = pts[k + 1]; pc = qc;
        }
      }
      strokeBands(ctx, energy, PAIR_A);
    }

    function render(ctx, scale, layers) {
      layers = layers || {};
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      ctx.clearRect(0, 0, W, H);
      ctx.lineWidth = 1 / scale;   // one device pixel
      dev = scale;
      if (layers.grid !== false) drawGrid(ctx);
      if (layers.ripples !== false) drawRipples(ctx);
      if (layers.particles !== false) drawTrails(ctx);
      if (layers.tracks !== false) drawTracks(ctx);
    }

    sim.step = step;
    sim.render = render;
    sim.accel = function (x, y) { return accel(x, y, [0, 0]); };
    sim.lens = function (x, y) { return lens(x, y, [0, 0]); };
    sim.rippleField = rippleField;
    sim.rippleWave = function (i, x, y) { return rippleWave(sim.ripples[i], x, y); };
    sim.rippleAmp = function (i) { return rippleAmp(sim.ripples[i]); };
    sim.rippleRadius = function (i) { return RIP_C * (sim.t - sim.ripples[i].t0); };
    sim.addRipple = addRipple;
    sim.calm = function (x, y) { return calmAt(calm, x, y); };
    sim.resize = resize;
    sim.pairEvent = pairEvent;

    moveMasses();
    for (var n = 0; n < sim.target; n++) sim.particles.push(spawn(true));
    sim.nextPair = V.pair * (0.3 + R() * 0.7);
    sim.nextRipple = V.ripple ? V.ripple * (0.3 + R() * 0.5) : 0;
    return sim;
  }

  // ---- the page -------------------------------------------------------------------------
  function intParam(q, name, lo, hi) {
    var v = q.get(name);
    if (v === null || !/^[0-9]{1,9}$/.test(v)) return null;
    var n = parseInt(v, 10);
    return n < lo ? lo : n > hi ? hi : n;
  }

  function tokens() {
    var cs = getComputedStyle(document.documentElement);
    function rgb(name, dflt) {
      var m = /^\s*#([0-9a-f]{6})\s*$/i.exec(cs.getPropertyValue(name));
      if (!m) return dflt;
      var h = parseInt(m[1], 16);
      return [h >> 16, (h >> 8) & 255, h & 255];
    }
    return { ink: rgb("--ink", [14, 17, 22]), energy: rgb("--energy", [255, 77, 46]) };
  }

  function start() {
    var canvas = document.querySelector("canvas[data-field]");
    var hero = canvas && canvas.parentElement;
    var api = window.OPPField;
    if (!canvas || !hero || !canvas.getContext) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var q = new URLSearchParams(location.search);
    var variant = q.get("bg");
    if (!Object.prototype.hasOwnProperty.call(VARIANTS, variant)) variant = DEFAULT_VARIANT;
    var seed = intParam(q, "seed", 0, 4294967295);
    var freeze = intParam(q, "freeze", 0, MAX_FREEZE);
    var reduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
    var mode = freeze !== null ? "freeze" : reduce && reduce.matches ? "still" : "live";
    if (seed === null) seed = mode === "live" ? Math.floor(Math.random() * 4294967295) : STILL_SEED;
    var tok = tokens(), sim = null, scale = 1, W = 0, H = 0;
    var raf = 0, last = 0, accT = 0, visible = !document.hidden, onScreen = true;
    var stats = { variant: variant, seed: seed, mode: mode, frames: 0, steps: 0, particles: 0, target: 0,
                  shed: 0, running: false, scale: 1, w: 0, h: 0, ready: false };
    var shedFactor = 1, base = 0, first = [], slow = [], sinceShed = 0;

    function calmBoxes() {
      var r0 = canvas.getBoundingClientRect(), out = [];
      var els = hero.querySelectorAll("[data-calm]");
      for (var i = 0; i < els.length; i++) {
        var r = els[i].getBoundingClientRect();
        if (r.width && r.height) out.push([r.left - r0.left, r.top - r0.top, r.right - r0.left, r.bottom - r0.top]);
      }
      return out;
    }

    function build() {
      W = canvas.clientWidth;
      H = canvas.clientHeight;
      scale = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(W * scale);
      canvas.height = Math.round(H * scale);
      sim = create({ w: W, h: H, seed: seed, variant: variant, calm: calmBoxes(), ink: tok.ink, energy: tok.energy });
      var target = Math.round(sim.target * shedFactor);
      sim.resize(target);
      var steps = mode === "freeze" ? freeze : mode === "still" ? STILL_STEPS : WARMUP;
      for (var i = 0; i < steps; i++) sim.step();
      stats.steps = sim.n;
      stats.w = W; stats.h = H; stats.scale = scale;
      stats.target = sim.target;
      draw();
      api.sim = sim;
    }

    function draw() {
      sim.render(ctx, scale);
      stats.frames++;
      stats.particles = sim.particles.length;
      stats.steps = sim.n;
    }

    function running() { return mode === "live" && visible && onScreen && sim !== null; }

    function watchLoad(dt) {
      // Shed particles when frames keep arriving late: more than a third of the last 45
      // frames took over 1.7 display periods. The period is the median of the first 30
      // intervals, read as at most 17.5 ms so that a page that starts overloaded still sheds.
      if (!base) {
        first.push(dt);
        if (first.length < 30) return;
        first.sort(function (a, b) { return a - b; });
        base = Math.min(Math.max(first[15], 6.9), 17.5);
      }
      slow.push(dt > 1.7 * base ? 1 : 0);
      if (slow.length > 45) slow.shift();
      sinceShed++;
      var late = 0;
      for (var i = 0; i < slow.length; i++) late += slow[i];
      if (slow.length >= 45 && late > 15 && sinceShed > 90 && shedFactor > 0.36) {
        shedFactor *= 0.8;
        sim.resize(Math.round(sim.target * 0.8));
        stats.target = sim.target;
        stats.shed++;
        sinceShed = 0;
        slow.length = 0;
      }
    }

    function frame(ts) {
      raf = 0;
      if (!running()) { stats.running = false; return; }
      if (last) {
        var dt = ts - last;
        if (dt > 0 && dt < 250) { accT += dt / 1000; watchLoad(dt); } else accT += DT;
      }
      last = ts;
      var n = 0;
      while (accT >= DT && n < 4) { sim.step(); accT -= DT; n++; }
      if (n === 4) accT = 0;
      draw();
      raf = requestAnimationFrame(frame);
    }

    function update() {
      var on = running();
      stats.running = on;
      if (on && !raf) { last = 0; accT = 0; slow.length = 0; raf = requestAnimationFrame(frame); }
      if (!on && raf) { cancelAnimationFrame(raf); raf = 0; }
    }

    function local(e) {
      var r = canvas.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top, inside: e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom };
    }
    function pointer(e) {
      if (mode !== "live" || !sim) return;
      var p = local(e);
      sim.pointer = p.inside ? { x: p.x, y: p.y, gm: sim.masses[0].gm * 0.9, soft: 34 * sim.scale } : null;
    }

    document.addEventListener("visibilitychange", function () { visible = !document.hidden; update(); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { onScreen = es[es.length - 1].isIntersecting; update(); }).observe(hero);
    }
    window.addEventListener("pointermove", pointer, { passive: true });
    window.addEventListener("pointerdown", function (e) {
      if (mode !== "live" || !sim) return;
      var p = local(e);
      if (!p.inside) return;
      pointer(e);
      sim.addRipple(p.x, p.y, 1);
    }, { passive: true });
    window.addEventListener("pointerup", function (e) { if (e.pointerType !== "mouse" && sim) sim.pointer = null; }, { passive: true });
    document.addEventListener("pointerleave", function () { if (sim) sim.pointer = null; });
    var pending = 0;
    function relayout() {
      clearTimeout(pending);
      pending = setTimeout(function () {
        var nw = canvas.clientWidth, nh = canvas.clientHeight;
        if (!sim || nw !== W || nh !== H || Math.min(window.devicePixelRatio || 1, 2) !== scale) build();
      }, 150);
    }
    window.addEventListener("resize", relayout);
    if (reduce && reduce.addEventListener) {
      reduce.addEventListener("change", function () {
        if (freeze === null) { mode = reduce.matches ? "still" : "live"; build(); update(); }
      });
    }

    api.page = { stats: function () { return JSON.parse(JSON.stringify(stats)); }, canvas: canvas };
    // Start once the fonts are in, so the calm zone is measured on the final text boxes. If they
    // take longer than 3 s, start anyway and measure again when they arrive.
    var fonts = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    var booted = false;
    function boot() {
      build();
      if (!booted) { booted = true; stats.ready = true; update(); }
      return api.page.stats();
    }
    api.ready = new Promise(function (resolve) {
      var timer = setTimeout(function () { timer = 0; resolve(boot()); }, 3000);
      fonts.then(function () {
        var late = !timer;
        clearTimeout(timer);
        timer = 0;
        var s = boot();
        if (!late) resolve(s);
      });
    });
  }

  function copyControl() {
    var btn = document.querySelector("[data-copy]"), line = document.querySelector("[data-agent-line]");
    var status = document.querySelector("[data-copy-status]");
    if (!btn || !line) return;
    var label = btn.textContent, timer = 0;
    function done(ok) {
      btn.textContent = ok ? "Copied" : "Press Ctrl+C";
      if (status) status.textContent = ok ? "The agent line is on the clipboard." : "Select the line and copy it.";
      clearTimeout(timer);
      timer = setTimeout(function () { btn.textContent = label; if (status) status.textContent = ""; }, 1800);
    }
    function select() {
      var range = document.createRange();
      range.selectNodeContents(line);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      return sel;
    }
    function fallback() {
      var ok = false;
      try { select(); ok = document.execCommand("copy"); } catch (e) { ok = false; }
      done(ok);
    }
    btn.addEventListener("click", function () {
      var text = line.textContent.trim();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
      } else fallback();
    });
    btn.hidden = false;
  }

  window.OPPField = { create: create, variants: Object.keys(VARIANTS), defaultVariant: DEFAULT_VARIANT,
                      trailAlpha: trailAlpha, trackAlpha: trackAlpha, calmAt: calmAt, calmZone: calmZone,
                      constants: { DT: DT, TRAIL: TRAIL, EVERY: EVERY, TRAIL_STEPS: TRAIL_STEPS, PAD: PAD,
                                   FADE: FADE, STILL_STEPS: STILL_STEPS, STILL_SEED: STILL_SEED,
                                   WARMUP: WARMUP, PAIR_LIFE: PAIR_LIFE, PAIR_IN: PAIR_IN, PAIR_A: PAIR_A,
                                   RIP_C: RIP_C, SUB: SUB, BANDS: BANDS, LENS_IN: LENS_IN, LENS_OUT: LENS_OUT } };
  copyControl();
  start();
})();
