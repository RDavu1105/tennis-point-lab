import json

import streamlit as st
import streamlit.components.v1 as components

TEMPLATE = r"""
<div id="wrap" style="font-family: -apple-system, Helvetica, Arial, sans-serif; color: #eee;">
  <canvas id="court" role="img" style="width: 100%; display: block; border-radius: 10px;"></canvas>
  <div style="display: flex; gap: 8px; align-items: center; margin-top: 8px; padding: 8px 10px; background: #1b1f24; border-radius: 10px;">
    <button id="play" class="btn" aria-label="Play or pause the replay">❚❚ Pause</button>
    <button id="replay" class="btn" aria-label="Replay this point from the start">↺ Replay</button>
    <label for="speed" style="margin-left: 12px; font-size: 14px; color: #eee;">Speed</label>
    <select id="speed" class="btn" aria-label="Replay speed">
      <option value="0.5">0.5x</option>
      <option value="1" selected>1x</option>
      <option value="2">2x</option>
    </select>
  </div>
</div>
<style>
  body { margin: 0; background: transparent; }
  .btn { background: #333; color: #eee; border: 1px solid #555; border-radius: 6px; padding: 6px 12px; font-size: 14px; cursor: pointer; }
  .btn:hover { background: #444; }
</style>
<script>
const D = __DATA__;

const canvas = document.getElementById("court");
canvas.setAttribute("aria-label", D.summary || "Animated tennis point replay");
const ctx = canvas.getContext("2d");
const CANVAS_HEIGHT = __HEIGHT__;
let W = 0, H = CANVAS_HEIGHT;

function resize() {
  const ratio = window.devicePixelRatio || 1;
  W = canvas.clientWidth;
  canvas.width = W * ratio;
  canvas.height = H * ratio;
  canvas.style.height = H + "px";
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  fitCamera();
}

// ---------- Camera: a simple broadcast-style perspective ----------
const CAM = { y: -30, h: 11 };
let view = { scale: 1, offX: 0, offY: 0 };

function raw(x, y, z) {
  const d = y - CAM.y;
  return [x / d, (CAM.h - z) / d];
}

function compact() {
  return W < 600;
}

function overlayHeight() {
  return compact() ? 204 : 122;
}

function fitCamera() {
  const pts = [];
  for (const x of [-7, 7]) for (const y of [-14, 13.5]) for (const z of [0, 2.4]) pts.push(raw(x, y, z));
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const pad = 16;
  const top = overlayHeight();
  const widthScale = (W - 2 * pad) / (maxX - minX);
  H = Math.min(CANVAS_HEIGHT, Math.round(top + pad + widthScale * (maxY - minY)));
  canvas.height = H * (window.devicePixelRatio || 1);
  canvas.style.height = H + "px";
  ctx.setTransform(window.devicePixelRatio || 1, 0, 0, window.devicePixelRatio || 1, 0, 0);
  view.scale = Math.min(widthScale, (H - top - pad) / (maxY - minY));
  view.offX = W / 2 - view.scale * (minX + maxX) / 2;
  view.offY = top + (H - top - pad) / 2 - view.scale * (minY + maxY) / 2;
}

function P(x, y, z = 0) {
  const r = raw(x, y, z);
  return [view.offX + view.scale * r[0], view.offY + view.scale * r[1]];
}

function metersToPixels(y) {
  return view.scale / (y - CAM.y);
}

// ---------- Timing ----------
const SPEED = { serve: 46, f: 30, b: 30, r: 22, s: 22, v: 24, z: 24, o: 34, p: 34,
                u: 12, y: 12, l: 14, m: 14, h: 22, i: 22, j: 28, k: 28, t: 20, q: 26 };
const APEX = { serve: 0.25, f: 1.5, b: 1.5, r: 0.8, s: 0.8, v: 0.5, z: 0.5, o: 0.3, p: 0.3,
               u: 1.6, y: 1.6, l: 5.5, m: 5.5, h: 0.9, i: 0.9, j: 1.0, k: 1.0, t: 1.2, q: 1.2 };
const SLOW_MOTION = 2.0;
const NET_SHOTS = new Set(["v", "z", "o", "p", "j", "k"]);
const BACKHAND = new Set(["b", "s", "z", "p", "y", "m", "i", "k"]);
const DROP_SHOTS = new Set(["u", "y"]);
const PLAYER_COLORS = ["#f5f5f5", "#ff7f50"];
function contactHeight(shot) {
  if (shot.code === "serve") return 2.8;
  if (shot.code === "o" || shot.code === "p") return 2.7;
  if (shot.code === "h" || shot.code === "i") return 0.4;
  if (shot.low) return 0.35;
  if (shot.in_air && "fbrs".includes(shot.code)) return 0.9;
  if (NET_SHOTS.has(shot.code)) return 1.3;
  return 1.0;
}
function clearNet(from, to, z0, z1, apex, intoNet) {
  if (intoNet || Math.sign(from[1]) === Math.sign(to[1]) || to[1] === 0) return apex;
  const u = (0 - from[1]) / (to[1] - from[1]);
  const base = lerp(z0, z1, u);
  const needed = (1.15 - base) / (4 * u * (1 - u));
  return Math.max(apex, needed);
}
function isShort(shot) { return shot.short || DROP_SHOTS.has(shot.code); }
const FAULT_WORDS = {
  "net": "Into the net", "deep": "Long", "wide": "Wide", "wide and deep": "Long and wide",
  "foot fault": "Foot fault", "time violation": "Time violation", "shank": "Mishit", "unknown": "Missed",
};

function dist(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1]); }
function lerp(a, b, u) { return a + (b - a) * u; }
function ease(u) { return u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2; }
function key(shot) { return shot.code === "serve" ? "serve" : shot.code; }

const shots = D.shots;
const contactTimes = [];
const segments = [];
let endTime = 0;

function addEnding(shot, t) {
  if (shot.error === "net") {
    const dir = Math.sign(shot.to[1] - shot.from[1]) || 1;
    segments.push({ t0: t, t1: t + 0.4, p0: [...shot.to, 0.45], p1: [shot.to[0], -dir * 0.4, 0], apex: 0.1 });
    return t + 0.4;
  }
  const dx = shot.to[0] - shot.from[0], dy = shot.to[1] - shot.from[1];
  const len = Math.hypot(dx, dy) || 1;
  const carry = shot.error || isShort(shot) ? 2.5 : 6;
  const end = [shot.to[0] + dx / len * carry, shot.to[1] + dy / len * carry];
  segments.push({ t0: t, t1: t + 0.7, p0: [...shot.to, 0], p1: [...end, 0.3], apex: 0.9 });
  return t + 0.7;
}

// How fast players can run in the replay (meters per replay second). The replay runs at half speed,
// so 4.2 here is about 8.4 m/s in real time, a full sprint.
const VMAX = 4.2;
// After the opponent hits, players split step and read the ball before they start running.
const REACT = 0.22;
const OVERHEAD_CODES = new Set(["o", "p"]);
const LOB_CODES = new Set(["l", "m"]);

function hasTag(shot, tag) { return (shot.tags || []).includes(tag); }

function nextOwnShot(role, i) {
  for (let k = i + 1; k < shots.length; k++) if (shots[k].hitter === role && !shots[k].fault) return shots[k];
  return null;
}

// Where a player heads after hitting shot i: back to the baseline, holding at the net,
// or still closing in if their next shot is a volley.
function recoverSpot(role, i) {
  const shot = shots[i];
  const depth = Math.abs(shot.from[1]);
  const next = nextOwnShot(role, i);
  let y;
  if (shot.code === "serve") y = shot.approach ? 7.5 : 12.3;
  else if (next && (next.in_air || NET_SHOTS.has(next.code)) && (shot.approach || depth < 9.5)) {
    y = lerp(depth, Math.abs(feetFor(role, next)[1]), 0.6);
  } else if (shot.approach || depth < 7) y = Math.max(3.5, Math.min(depth, 6));
  else y = 12.4;
  return [shot.from[0] * 0.35, SIDE[role] * y];
}

// Where a player is standing at the moment the opponent hits shot i.
function spotBefore(role, i) {
  for (let k = i - 1; k >= 0; k--) if (shots[k].hitter === role && !shots[k].fault) return recoverSpot(role, k);
  return role === "returner" ? returnerReady(shots.some(s => s.fault)) : [shots[0].from[0], shots[0].from[1]];
}

function buildTimeline() {
  segments.length = 0;
  contactTimes.length = 0;
  let t = D.label_before ? 2.4 : 0.6;
  shots.forEach((shot, i) => {
    contactTimes.push(t);
    const short = isShort(shot) && shot.code !== "serve";
    const speed = short ? Math.min(SPEED[key(shot)] || 26, 13) : (SPEED[key(shot)] || 26);
    const z0 = contactHeight(shot);
    let flight = Math.max(0.35, dist(shot.from, shot.to) / speed) * SLOW_MOTION;
    const next = shots[i + 1];
    const landZ = shot.volleyed && next ? contactHeight(next) : (shot.error === "net" ? 0.45 : 0);
    let apex = APEX[key(shot)] || 1.2;
    if (shot.lofted) apex = 3.6;
    else if (shot.low) apex = 0.35;
    else if (shot.volleyed) apex = Math.min(apex, 0.8);
    else if (short) apex = Math.max(apex, 1.1);
    apex = clearNet(shot.from, shot.to, z0, landZ, apex, shot.error === "net");

    const rallyGoesOn = next && !shot.fault;
    let after = 0;
    if (rallyGoesOn && !shot.volleyed) {
      after = Math.max(0.25, dist(shot.to, next.from) / (speed * 0.55)) * SLOW_MOTION;
    }
    // If the other player couldn't get there at a full sprint, the ball must have floated longer.
    // Soft shots (drops, lobs, moonballs) can slow down a lot; hard drives only a little.
    if (rallyGoesOn) {
      const need = dist(spotBefore(next.hitter, i), feetFor(next.hitter, next));
      const available = Math.max(0.3, flight + after - REACT);
      const soft = short || shot.lofted || LOB_CODES.has(shot.code);
      const scale = Math.min(soft ? 1.8 : 1.4, Math.max(1, need / (VMAX * available)));
      flight *= scale;
      after *= scale;
    }

    const curve = hasTag(shot, "sidespin") ? 0.8 * (Math.sign(shot.to[0] - shot.from[0]) || 1) : 0;
    segments.push({ t0: t, t1: t + flight, p0: [...shot.from, z0], p1: [...shot.to, landZ], apex, curve });
    t += flight;
    shot.landTime = t;

    if (rallyGoesOn && shot.volleyed) {
      // hit out of the air, so there's no bounce before the next shot
    } else if (rallyGoesOn) {
      const z1 = contactHeight(next);
      const bounce = short ? 0.35 : 0.7;
      segments.push({ t0: t, t1: t + after, p0: [...shot.to, 0], p1: [...next.from, z1], apex: bounce });
      t += after;
    } else {
      t = addEnding(shot, t);
      if (next) {
        segments.push({ t0: t, t1: t + 1.8, p0: [...next.from, 2.8], p1: [...next.from, 2.8], apex: 0, hidden: true });
        t += 1.8;
      }
    }
  });
  endTime = t;
}

const phase = { landing: 0, score: 0, event: 0, finish: 0 };

function buildPhases() {
  phase.landing = segments.length ? segments[segments.length - 1].t0 : endTime;
  phase.score = Math.max(endTime, phase.landing + 1.6);
  phase.event = phase.score + 0.5;
  phase.finish = phase.event + 3.5;
}

function segmentAt(t) {
  for (const s of segments) if (t <= s.t1) return s;
  return segments[segments.length - 1];
}

function ballAt(t) {
  const s = segmentAt(t);
  if (!s) return [0, 0, 0];
  const u = Math.max(0, Math.min(1, (t - s.t0) / (s.t1 - s.t0)));
  const bend = (s.curve || 0) * 4 * u * (1 - u);
  return [lerp(s.p0[0], s.p1[0], u) + bend, lerp(s.p0[1], s.p1[1], u),
          lerp(s.p0[2], s.p1[2], u) + s.apex * 4 * u * (1 - u)];
}

// ---------- Players ----------
const SIDE = D.sides;
function rightSign(role) { return -SIDE[role]; }
function racketSide(role, shot) {
  return BACKHAND.has(shot.code) ? -rightSign(role) : rightSign(role);
}
function feetFor(role, shot) {
  if (shot.code === "serve") return [shot.from[0], shot.from[1] - SIDE[role] * 0.3];
  const reach = shot.low ? 0.35 : 0.6;
  const behind = shot.low ? 0.5 : 0.3;
  return [shot.from[0] - racketSide(role, shot) * reach, shot.from[1] - SIDE[role] * behind];
}

// A point partway from a toward b, never more than maxDist away from a.
function toward(a, b, maxDist) {
  const d = dist(a, b);
  if (d <= maxDist) return b;
  return [lerp(a[0], b[0], maxDist / d), lerp(a[1], b[1], maxDist / d)];
}

function returnerReady(secondServe) {
  const right = rightSign("returner");
  const towardBox = D.deuce_court ? right : -right;
  return [towardBox * 2.6, SIDE.returner * (secondServe ? 11.9 : 12.7)];
}

const tracks = { server: [], returner: [] };
const slides = [];
const splitSteps = { server: [], returner: [] };

// When a player slides into a shot, by surface. Distances in meters, speeds in replay m/s.
// Clay: almost any hard run ends in a long slide. Hard and grass: only big, fast runs, and shorter.
const SLIDE_RULES = {
  Clay:  { minDist: 2.0, minSpeed: 2.0, share: 0.25, minLen: 0.9, maxLen: 2.2 },
  Grass: { minDist: 3.5, minSpeed: 3.0, share: 0.15, minLen: 0.5, maxLen: 0.9 },
  Hard:  { minDist: 3.5, minSpeed: 3.0, share: 0.15, minLen: 0.5, maxLen: 1.0 },
};
const SLIDE = SLIDE_RULES[D.surface] || SLIDE_RULES.Hard;

function slideLength(shot, start, end, time) {
  if (shot.code === "serve" || OVERHEAD_CODES.has(shot.code)) return 0;
  const d = dist(start, end);
  const forced = hasTag(shot, "slide");
  if (!forced && shot.in_air) return 0;
  if (!forced && (d < SLIDE.minDist || d / Math.max(0.2, time) < SLIDE.minSpeed)) return 0;
  if (d < 0.8) return 0;
  return Math.min(d * 0.6, Math.max(SLIDE.minLen, Math.min(SLIDE.maxLen, d * SLIDE.share)));
}

// Run from start to end, arriving at time t1. A run that ends in a slide speeds up first,
// then glides and slows down into the shot, with no jump in speed between the two.
function addRun(role, t0, start, end, t1, shot) {
  const len = slideLength(shot, start, end, t1 - t0);
  if (!len) { tracks[role].push({ t: t1, p: end }); return; }
  const d = dist(start, end);
  const dir = [(end[0] - start[0]) / d, (end[1] - start[1]) / d];
  const slideStart = [end[0] - dir[0] * len, end[1] - dir[1] * len];
  const tSlide = t0 + (t1 - t0) * (d - len) / d;
  tracks[role].push({ t: tSlide, p: slideStart, mode: "in" });
  tracks[role].push({ t: t1, p: end, mode: "out" });
  slides.push({ role, t0: tSlide, t1, a: slideStart, b: end, dir });
}

function buildPlayerTracks() {
  slides.length = 0;
  splitSteps.server.length = 0;
  splitSteps.returner.length = 0;
  tracks.server = [{ t: 0, p: [shots[0].from[0], shots[0].from[1]] }];
  tracks.returner = [{ t: 0, p: returnerReady(false) }];

  shots.forEach((shot, i) => {
    const hitter = shot.hitter;
    const receiver = hitter === "server" ? "returner" : "server";
    const t = contactTimes[i];
    const nextTime = contactTimes[i + 1] !== undefined ? contactTimes[i + 1] : endTime;

    if (shot.fault) {
      const serverNow = tracks[hitter][tracks[hitter].length - 1].p;
      const returnerNow = tracks[receiver][tracks[receiver].length - 1].p;
      const nextSpot = shots[i + 1] ? [shots[i + 1].from[0], shots[i + 1].from[1]] : serverNow;
      tracks[hitter].push({ t: nextTime, p: nextSpot });
      tracks[receiver].push({ t: shot.landTime + 0.4, p: returnerNow });
      tracks[receiver].push({ t: nextTime - 0.3, p: returnerReady(true) });
      return;
    }

    // The hitter finishes the swing (longer after a slide), then recovers.
    const slid = slides.some(s => s.role === hitter && Math.abs(s.t1 - t) < 1e-6);
    const hold = slid ? 0.4 : 0.15;
    const here = tracks[hitter][tracks[hitter].length - 1].p;
    tracks[hitter].push({ t: t + hold, p: here });
    if (shots[i + 1]) {
      tracks[hitter].push({ t: Math.max(t + hold + 0.1, nextTime), p: recoverSpot(hitter, i) });
    } else {
      // Point's over: only drift back as far as a real sprint allows before the replay ends.
      const time = Math.max(0.1, endTime - t - hold);
      tracks[hitter].push({ t: t + hold + time, p: toward(here, recoverSpot(hitter, i), VMAX * 0.6 * time) });
    }

    // The receiver split steps as the ball is hit, reads it, then runs to the next contact.
    const start = spotBefore(receiver, i);
    tracks[receiver].push({ t, p: start });
    splitSteps[receiver].push(t);
    const react = Math.min(REACT, 0.3 * (nextTime - t));
    let runFrom = start, t0 = t + react;
    if (hasTag(shot, "fake_drop")) {
      // Fooled by the drop shot motion: two steps in, then has to turn and react to the slice.
      runFrom = [start[0], start[1] - SIDE[receiver] * 0.9];
      tracks[receiver].push({ t: t + 0.3, p: runFrom });
      t0 = t + 0.45;
    }
    tracks[receiver].push({ t: t0, p: runFrom });

    const next = shots[i + 1];
    if (next) {
      addRun(receiver, t0, runFrom, feetFor(receiver, next), Math.max(t0 + 0.1, nextTime), next);
    } else {
      // Chasing a ball they won't reach: run toward it at sprint speed until the replay ends.
      const time = Math.max(0.1, endTime - t0);
      const chase = [lerp(runFrom[0], shot.to[0], 0.6), lerp(runFrom[1], shot.to[1] + SIDE[receiver] * 1.5, 0.6)];
      tracks[receiver].push({ t: t0 + time, p: toward(runFrom, chase, VMAX * 0.8 * time) });
    }
  });
  for (const role of ["server", "returner"]) tracks[role].sort((a, b) => a.t - b.t);
}

function playerAt(role, t) {
  const k = tracks[role];
  if (t <= k[0].t) return k[0].p;
  for (let i = 1; i < k.length; i++) {
    if (t <= k[i].t) {
      const span = k[i].t - k[i - 1].t;
      const u = span > 0 ? (t - k[i - 1].t) / span : 1;
      const mode = k[i].mode;
      const e = mode === "in" ? u * u : mode === "out" ? 1 - (1 - u) * (1 - u) : ease(u);
      return [lerp(k[i - 1].p[0], k[i].p[0], e), lerp(k[i - 1].p[1], k[i].p[1], e)];
    }
  }
  return k[k.length - 1].p;
}

// How deep into a slide the player is: 0 = not sliding, 1 = fully down.
function slideAt(role, t) {
  for (const s of slides) {
    if (s.role !== role || t < s.t0 || t > s.t1 + 0.4) continue;
    const down = Math.min(1, (t - s.t0) / 0.12);
    const up = t > s.t1 ? 1 - (t - s.t1) / 0.4 : 1;
    return { slide: s, amount: Math.max(0, Math.min(down, up)) };
  }
  return null;
}

function swingFor(role, t) {
  let best = null;
  shots.forEach((shot, i) => {
    if (shot.hitter !== role) return;
    const phase = (t - contactTimes[i]) / 0.3;
    if (phase >= -1.2 && phase <= 1.2) best = { shot, phase: Math.max(-1, Math.min(1, phase)) };
  });
  return best;
}

// ---------- Drawing ----------
function poly(points, fill, stroke, width = 2) {
  ctx.beginPath();
  points.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
  ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.stroke(); }
}

function line(a, b, color = "white", width = 2) {
  ctx.beginPath();
  ctx.moveTo(a[0], a[1]);
  ctx.lineTo(b[0], b[1]);
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.stroke();
}

function drawCourt() {
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, "#1b1f24");
  grad.addColorStop(1, "#2a2f36");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  poly([P(-9, -15), P(9, -15), P(9, 15), P(-9, 15)], D.surround_color);
  poly([P(-5.485, -11.885), P(5.485, -11.885), P(5.485, 11.885), P(-5.485, 11.885)], D.surface_color);

  const L = 11.885, S = 4.115, Dd = 5.485, SV = 6.4;
  const w = 2;
  line(P(-Dd, -L), P(Dd, -L), "white", w); line(P(-Dd, L), P(Dd, L), "white", w);
  line(P(-Dd, -L), P(-Dd, L), "white", w); line(P(Dd, -L), P(Dd, L), "white", w);
  line(P(-S, -L), P(-S, L), "white", w); line(P(S, -L), P(S, L), "white", w);
  line(P(-S, -SV), P(S, -SV), "white", w); line(P(-S, SV), P(S, SV), "white", w);
  line(P(0, -SV), P(0, SV), "white", w);
  line(P(0, -L), P(0, -L + 0.25), "white", w); line(P(0, L), P(0, L - 0.25), "white", w);
}

function drawNet() {
  const h = 0.914, post = 6.4;
  poly([P(-post, 0, 0), P(post, 0, 0), P(post, 0, h + 0.07), P(0, 0, h), P(-post, 0, h + 0.07)], "rgba(20,20,20,0.55)");
  ctx.save();
  ctx.strokeStyle = "rgba(255,255,255,0.12)";
  ctx.lineWidth = 1;
  for (let x = -post; x <= post; x += 0.4) line(P(x, 0, 0), P(x, 0, h), "rgba(255,255,255,0.12)", 1);
  ctx.restore();
  line(P(-post, 0, h + 0.07), P(0, 0, h), "white", 3);
  line(P(0, 0, h), P(post, 0, h + 0.07), "white", 3);
  line(P(-post, 0, 0), P(-post, 0, 1.07), "#ccc", 3);
  line(P(post, 0, 0), P(post, 0, 1.07), "#ccc", 3);
}

function swingProfile(shot) {
  const code = shot.code;
  if (code === "serve") return { overhead: true, zFrom: 1.2, zTo: 2.75, zEnd: 0.8, lift: 0.18, crouch: 0 };
  if (code === "o" || code === "p") return { overhead: true, zFrom: 1.7, zTo: 2.9, zEnd: 1.0, lift: 0.45, crouch: 0 };
  // Chop: racket starts high and cuts steeply down under the ball.
  if (hasTag(shot, "chop")) return { angleFrom: -15, angleTo: 35, zFrom: 1.6, zTo: 0.5, crouch: 0.3, lift: 0 };
  // Fake drop shot: shows the soft drop shot preparation, then switches to a slice at the last moment.
  if (hasTag(shot, "fake_drop")) return { fake: true, angleFrom: -45, angleTo: 50, zFrom: 1.35, zTo: 0.9, crouch: 0.12, lift: 0 };
  if ((code === "v" || code === "z") && shot.short) return { angleFrom: -15, angleTo: 10, zFrom: 1.1, zTo: 1.05, crouch: 0.2, lift: 0 };
  if (shot.low) return { angleFrom: -20, angleTo: 30, zFrom: 0.3, zTo: 0.55, crouch: 0.45, lift: 0 };
  if (shot.in_air && (code === "r" || code === "s")) return { angleFrom: -10, angleTo: 30, zFrom: 1.2, zTo: 0.7, crouch: 0.3, lift: 0 };
  if (shot.in_air && (code === "f" || code === "b")) return { angleFrom: -30, angleTo: 30, zFrom: 1.0, zTo: 1.1, crouch: 0.15, lift: 0 };
  if (code === "v" || code === "z") return { angleFrom: -25, angleTo: 25, zFrom: 1.15, zTo: 1.25, crouch: 0.15, lift: 0 };
  if (code === "h" || code === "i") return { angleFrom: -30, angleTo: 40, zFrom: 0.35, zTo: 0.65, crouch: 0.38, lift: 0 };
  if (code === "j" || code === "k") return { angleFrom: -70, angleTo: 80, zFrom: 1.3, zTo: 1.75, crouch: 0, lift: 0 };
  if (code === "r" || code === "s") return { angleFrom: -70, angleTo: 50, zFrom: 1.65, zTo: 0.9, crouch: 0.1, lift: 0 };
  if (code === "u" || code === "y") return { angleFrom: -45, angleTo: 15, zFrom: 1.35, zTo: 1.0, crouch: 0.12, lift: 0 };
  if (code === "l" || code === "m") return { angleFrom: -60, angleTo: 70, zFrom: 0.6, zTo: 2.1, crouch: 0.15, lift: 0 };
  return { angleFrom: -70, angleTo: 80, zFrom: 0.9, zTo: 1.5, crouch: 0.05, lift: 0 };
}

function drawPlayer(role, t) {
  const [x, y] = playerAt(role, t);
  const m = metersToPixels(y);
  const playerIndex = role === "server" ? D.server_index : 1 - D.server_index;
  const shirt = PLAYER_COLORS[playerIndex];
  const shorts = playerIndex === 0 ? "#1f3b73" : "#2b2b2b";
  const right = rightSign(role);

  const swing = swingFor(role, t);
  const profile = swing ? swingProfile(swing.shot) : null;
  const ph = swing ? swing.phase : 0;
  const bump = swing ? Math.max(0, 1 - Math.abs(ph + 0.15) * 1.3) : 0;
  // Split step: a small hop right as the opponent hits the ball.
  const hop = swing ? 0 : splitSteps[role].reduce((best, ts) => Math.max(best, 1 - Math.abs(t - ts) / 0.12), 0);
  const lift = (profile ? profile.lift * bump : 0) + 0.08 * Math.max(0, hop);
  const sliding = slideAt(role, t);
  const slideDown = sliding ? 0.38 * sliding.amount : 0;
  const crouch = (profile ? profile.crouch * Math.max(0, 1 - Math.abs(ph) * 0.8) : 0) + slideDown;
  const before = playerAt(role, t - 0.06);
  const speedNow = Math.hypot(x - before[0], y - before[1]) / 0.06;

  ctx.beginPath();
  const foot = P(x, y, 0);
  const shadowScale = 1 - lift * 0.6;
  ctx.ellipse(foot[0], foot[1], 0.45 * m * shadowScale, 0.16 * m * shadowScale, 0, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(0,0,0,0.35)";
  ctx.fill();

  const hip = 0.9 - crouch + lift;
  const skin = "#e8c9a8";
  if (sliding && sliding.amount > 0.3) {
    // Slide: front leg stretched out in the direction of the slide, back knee bent low to the ground.
    const [dx, dy] = sliding.slide.dir;
    const side = [-dy, dx];
    const frontKnee = P(x + dx * 0.38 + side[0] * 0.1, y + dy * 0.38 + side[1] * 0.1, 0.3);
    const frontFoot = P(x + dx * 0.72 + side[0] * 0.12, y + dy * 0.72 + side[1] * 0.12, 0.02);
    const backKnee = P(x - dx * 0.1 - side[0] * 0.12, y - dy * 0.1 - side[1] * 0.12, 0.14);
    const backFoot = P(x - dx * 0.42 - side[0] * 0.15, y - dy * 0.42 - side[1] * 0.15, 0.03);
    line(P(x + side[0] * 0.1, y + side[1] * 0.1, hip), frontKnee, skin, 0.13 * m);
    line(frontKnee, frontFoot, skin, 0.12 * m);
    line(P(x - side[0] * 0.1, y - side[1] * 0.1, hip), backKnee, skin, 0.13 * m);
    line(backKnee, backFoot, skin, 0.12 * m);
  } else {
    // Legs swing more the faster the player is running, and stay still when standing.
    const stride = lift > 0 ? 0 : Math.min(1, speedNow / 2.2) * 0.14;
    const running = Math.sin(t * 16) * stride;
    const knee = crouch * 0.6;
    line(P(x - 0.12, y, hip), P(x - 0.18 - knee + running, y, lift + 0.45 - crouch * 0.5), skin, 0.13 * m);
    line(P(x - 0.18 - knee + running, y, lift + 0.45 - crouch * 0.5), P(x - 0.15 + running, y, lift), skin, 0.12 * m);
    line(P(x + 0.12, y, hip), P(x + 0.18 + knee - running, y, lift + 0.45 - crouch * 0.5), skin, 0.13 * m);
    line(P(x + 0.18 + knee - running, y, lift + 0.45 - crouch * 0.5), P(x + 0.15 - running, y, lift), skin, 0.12 * m);
  }
  poly([P(x - 0.2, y, hip + 0.05), P(x + 0.2, y, hip + 0.05), P(x + 0.2, y, hip - 0.2), P(x - 0.2, y, hip - 0.2)], shorts);
  poly([P(x - 0.24, y, hip + 0.58), P(x + 0.24, y, hip + 0.58), P(x + 0.2, y, hip + 0.02), P(x - 0.2, y, hip + 0.02)], shirt);
  const head = P(x, y, hip + 0.76);
  ctx.beginPath();
  ctx.arc(head[0], head[1], 0.13 * m, 0, Math.PI * 2);
  ctx.fillStyle = "#e8c9a8";
  ctx.fill();

  const shoulderZ = hip + 0.5;
  let tipX, tipY, tipZ, shoulderX;
  if (profile && profile.overhead) {
    const side = swing.shot.code === "p" ? -right : right;
    shoulderX = x + side * 0.22;
    tipX = shoulderX + side * 0.1;
    tipY = y;
    tipZ = (ph <= 0 ? lerp(profile.zFrom, profile.zTo, ph + 1) : lerp(profile.zTo, profile.zEnd, ph)) + lift;
    const otherArm = P(x - side * 0.22, y, shoulderZ);
    const pointUp = P(x - side * 0.3, y, shoulderZ + (ph < 0 ? 0.7 : 0.2));
    line(otherArm, pointUp, "#e8c9a8", 0.08 * m);
  } else {
    const side = swing ? racketSide(role, swing.shot) : right;
    shoulderX = x + side * 0.22;
    const forward = -SIDE[role];
    const p = profile || { angleFrom: -20, angleTo: -20, zFrom: 1.0, zTo: 1.0 };
    let u = swing ? (ph + 1) / 2 : 0;
    // The fake holds the drop shot shape, then the racket whips through as a slice.
    if (p.fake && swing) u = ph < -0.2 ? 0.1 * (ph + 1) : lerp(0.08, 1, (ph + 0.2) / 1.2);
    const angle = lerp(p.angleFrom, p.angleTo, u) * Math.PI / 180;
    const reach = 0.75;
    tipX = shoulderX + side * reach * Math.cos(angle);
    tipY = y + forward * reach * Math.sin(angle);
    tipZ = lerp(p.zFrom, p.zTo, u) - crouch * 0.5;
  }
  const shoulder = P(shoulderX, y, shoulderZ);
  const hand = P(lerp(shoulderX, tipX, 0.45), lerp(y, tipY, 0.45), lerp(shoulderZ, tipZ, 0.45));
  const tip = P(tipX, tipY, tipZ);
  line(shoulder, hand, "#e8c9a8", 0.09 * m);
  line(hand, tip, "#222", 0.05 * m);
  ctx.beginPath();
  ctx.ellipse(tip[0], tip[1], 0.14 * m, 0.1 * m, 0, 0, Math.PI * 2);
  ctx.strokeStyle = "#222";
  ctx.lineWidth = Math.max(1.5, 0.03 * m);
  ctx.stroke();

  ctx.font = "600 14px -apple-system, Helvetica, Arial";
  ctx.textAlign = "center";
  ctx.fillStyle = "white";
  const label = SIDE[role] < 0 ? P(x, y, -0.6) : P(x, y, 2.15);
  ctx.fillText(D.names[role], label[0], label[1]);
}

// Marks left on the court: slide marks and ball marks on clay, faint scuffs on grass.
function drawGroundMarks(t) {
  const clay = D.surface === "Clay", grass = D.surface === "Grass";
  if (!clay && !grass) return;

  if (clay) {
    shots.forEach((shot, i) => {
      const next = shots[i + 1];
      if (shot.landTime === undefined || t < shot.landTime) return;
      if (shot.error === "net" || (shot.volleyed && next && !shot.fault)) return;
      const c = P(shot.to[0], shot.to[1], 0);
      const m = metersToPixels(shot.to[1]);
      ctx.beginPath();
      ctx.ellipse(c[0], c[1], 0.16 * m, 0.06 * m, 0, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(120, 52, 28, 0.55)";
      ctx.fill();
    });
  }

  slides.forEach(s => {
    if (t < s.t0) return;
    const u = Math.min(1, (t - s.t0) / (s.t1 - s.t0));
    const e = 1 - (1 - u) * (1 - u);
    const [dx, dy] = s.dir;
    const side = [-dy * 0.2, dx * 0.2];
    const a = [s.a[0] + dx * 0.5, s.a[1] + dy * 0.5];
    const b = [lerp(s.a[0], s.b[0], e) + dx * 0.6, lerp(s.a[1], s.b[1], e) + dy * 0.6];
    const strip = [P(a[0] - side[0], a[1] - side[1]), P(b[0] - side[0], b[1] - side[1]),
                   P(b[0] + side[0], b[1] + side[1]), P(a[0] + side[0], a[1] + side[1])];
    if (clay) {
      poly(strip, "rgba(238, 178, 135, 0.9)", "rgba(125, 55, 30, 0.55)", 1.5);
      const pile = P(b[0] + dx * 0.12, b[1] + dy * 0.12);
      const m = metersToPixels(b[1]);
      ctx.beginPath();
      ctx.ellipse(pile[0], pile[1], 0.2 * m, 0.08 * m, 0, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(150, 66, 36, 0.6)";
      ctx.fill();
    } else {
      poly(strip, "rgba(215, 235, 170, 0.3)");
    }
  });
}

// Clay dust kicked up during a slide.
function drawDust(t) {
  if (D.surface !== "Clay") return;
  slides.forEach(s => {
    for (let k = 0; k < 10; k++) {
      const share = k / 9;
      const birth = s.t0 + (s.t1 - s.t0) * share;
      const age = t - birth;
      if (age < 0 || age > 1.0) continue;
      const e = 1 - (1 - share) * (1 - share);
      const x = lerp(s.a[0], s.b[0], e) + s.dir[0] * 0.6 + Math.sin(k * 2.3) * 0.25;
      const y = lerp(s.a[1], s.b[1], e) + s.dir[1] * 0.6 + Math.cos(k * 1.7) * 0.15;
      const c = P(x, y, 0.1 + 0.4 * age);
      const m = metersToPixels(y);
      ctx.beginPath();
      ctx.arc(c[0], c[1], (0.12 + 0.45 * age) * m, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(210, 145, 105, ${0.35 * (1 - age)})`;
      ctx.fill();
    }
  });
}

function drawBall(t) {
  if (t < contactTimes[0] - 0.3) return;
  const seg = segmentAt(t);
  if (seg && seg.hidden) return;
  const [x, y, z] = ballAt(t);
  const m = metersToPixels(y);
  const shadow = P(x, y, 0);
  ctx.beginPath();
  ctx.ellipse(shadow[0], shadow[1], 0.12 * m, 0.05 * m, 0, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(0,0,0,0.4)";
  ctx.fill();
  const b = P(x, y, z);
  ctx.beginPath();
  ctx.arc(b[0], b[1], Math.max(3, 0.1 * m), 0, Math.PI * 2);
  ctx.fillStyle = "#e8ff3a";
  ctx.fill();
  ctx.strokeStyle = "#7a8a10";
  ctx.lineWidth = 1;
  ctx.stroke();
  return y;
}

function roundRect(x, y, w, h, r, fill) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
}

function fitText(text, maxWidth) {
  if (ctx.measureText(text).width <= maxWidth) return text;
  while (text.length > 1 && ctx.measureText(text + "…").width > maxWidth) text = text.slice(0, -1);
  return text + "…";
}

function cellLayout(rows, x0, boxW) {
  const right = x0 + boxW;
  const points = right - 26;
  const games = rows[0].games === null ? null : points - 44;
  const setsEnd = (games === null ? points : games) - 34;
  const sets = rows[0].sets.map((_, i) => setsEnd - (rows[0].sets.length - 1 - i) * 26);
  return { points, games, sets };
}

function drawRows(rows, x0, y0, boxW, alpha, flashFrom, t) {
  const rowH = 26;
  const cols = cellLayout(rows, x0, boxW);
  ctx.save();
  ctx.globalAlpha = alpha;
  rows.forEach((player, i) => {
    const y = y0 + 26 + rowH * i + 17;
    const glowFor = (key, index) => {
      if (!flashFrom) return 0;
      const before = flashFrom[i];
      const changed = index === undefined ? before[key] !== player[key] : before[key][index] !== player[key][index];
      if (!changed) return 0;
      return Math.max(0, 1 - (t - phase.score) / 1.4);
    };
    const glow = (x, w, strength) => {
      if (strength <= 0) return;
      ctx.save();
      ctx.globalAlpha = alpha * strength;
      roundRect(x - w / 2, y - 17, w, 23, 4, "#e8ff3a");
      ctx.restore();
    };

    if (player.serving) {
      ctx.beginPath();
      ctx.arc(x0 + 16, y - 5, 4, 0, Math.PI * 2);
      ctx.fillStyle = "#e8ff3a";
      ctx.fill();
    }
    ctx.textAlign = "left";
    ctx.fillStyle = "white";
    ctx.font = "600 15px -apple-system, Helvetica, Arial";
    const name = compact() ? player.name.split(" ").slice(-1)[0] : player.name;
    const firstCol = cols.sets.length ? cols.sets[0] : (cols.games !== null ? cols.games : cols.points);
    ctx.fillText(fitText(name, firstCol - x0 - 48), x0 + 28, y);

    ctx.textAlign = "center";
    player.sets.forEach((games, k) => {
      glow(cols.sets[k], 22, glowFor("sets", k));
      const other = rows[1 - i].sets[k];
      ctx.fillStyle = games > other ? "white" : "#999";
      ctx.font = "600 15px -apple-system, Helvetica, Arial";
      ctx.fillText(String(games), cols.sets[k], y);
      if (player.tiebreaks[k] !== null && player.tiebreaks[k] !== undefined) {
        ctx.font = "600 10px -apple-system, Helvetica, Arial";
        ctx.fillText(String(player.tiebreaks[k]), cols.sets[k] + 9, y - 9);
      }
    });
    if (cols.games !== null) {
      glow(cols.games, 30, glowFor("games"));
      ctx.fillStyle = glowFor("games") > 0.3 ? "#111" : "white";
      ctx.font = "700 16px -apple-system, Helvetica, Arial";
      ctx.fillText(String(player.games), cols.games, y);
    }
    glow(cols.points, 38, glowFor("points"));
    ctx.fillStyle = glowFor("points") > 0.3 ? "#111" : "#e8ff3a";
    ctx.font = "700 16px -apple-system, Helvetica, Arial";
    ctx.fillText(String(player.points), cols.points, y);
  });
  ctx.restore();
}

function sameShape(a, b) {
  return a[0].sets.length === b[0].sets.length && (a[0].games === null) === (b[0].games === null);
}

function drawScoreboard(x0, y0, boxW, t) {
  const before = D.scoreboard_before, after = D.scoreboard_after;
  const showAfter = t >= phase.score;
  const label = showAfter ? D.label_after : D.label_before;
  const setNumber = showAfter ? D.set_number_after : D.set_number_before;

  roundRect(x0, y0, boxW, 26 + 26 * 2 + 4, 8, "rgba(0,0,0,0.78)");
  ctx.textAlign = "left";
  ctx.fillStyle = "#aaa";
  ctx.font = "600 12px -apple-system, Helvetica, Arial";
  ctx.fillText(setNumber ? `SET ${setNumber}` : "FINAL", x0 + 12, y0 + 17);

  if (label) {
    ctx.font = "700 12px -apple-system, Helvetica, Arial";
    const text = fitText(label, boxW - 90);
    const w = ctx.measureText(text).width + 16;
    const pulse = 0.75 + 0.25 * Math.sin(t * 6);
    ctx.save();
    ctx.globalAlpha = label.includes("MATCH") || label.includes("SET POINT") || label.includes("BREAK") ? pulse : 1;
    roundRect(x0 + boxW - w - 10, y0 + 5, w, 17, 4, label.includes("MATCH") ? "#ff5a5a" : "#e8ff3a");
    ctx.restore();
    ctx.fillStyle = "#111";
    ctx.textAlign = "center";
    ctx.fillText(text, x0 + boxW - w / 2 - 10, y0 + 18);
  }

  if (!showAfter) {
    drawRows(before, x0, y0, boxW, 1, null, t);
  } else if (sameShape(before, after)) {
    const u = Math.min(1, (t - phase.score) / 0.45);
    if (u < 1) drawRows(before, x0, y0, boxW, 1 - u, null, t);
    drawRows(after, x0, y0, boxW, u, before, t);
  } else {
    const u = Math.min(1, (t - phase.score) / 0.45);
    if (u < 1) drawRows(before, x0, y0, boxW, 1 - u, null, t);
    drawRows(after, x0, y0, boxW, u, null, t);
  }
}

function drawShotCard(shot, x0, y0, boxW) {
  const lines = [shot.title, shot.detail].filter(Boolean);
  roundRect(x0, y0, boxW, 28 + lines.length * 20, 8, "rgba(0,0,0,0.72)");
  ctx.textAlign = "left";
  ctx.fillStyle = "#e8ff3a";
  ctx.font = "600 13px -apple-system, Helvetica, Arial";
  ctx.fillText(shot.counter, x0 + 12, y0 + 19);
  ctx.fillStyle = "white";
  ctx.font = "600 15px -apple-system, Helvetica, Arial";
  ctx.fillText(fitText(lines[0], boxW - 24), x0 + 12, y0 + 40);
  if (lines[1]) {
    ctx.fillStyle = "#ddd";
    ctx.font = "14px -apple-system, Helvetica, Arial";
    ctx.fillText(fitText(lines[1], boxW - 24), x0 + 12, y0 + 60);
  }
}

function activeFault(t) {
  for (let i = 0; i < shots.length - 1; i++) {
    const shot = shots[i];
    if (shot.fault && t >= shot.landTime && t < contactTimes[i + 1] - 0.15) return shot;
  }
  return null;
}

function markSpot(shot, t, color, label) {
  const [x, y] = shot.to;
  const m = metersToPixels(y);
  const c = P(x, y, 0);
  const pulse = 1 + 0.15 * Math.sin(t * 10);
  ctx.beginPath();
  ctx.ellipse(c[0], c[1], 0.45 * m * pulse, 0.18 * m * pulse, 0, 0, Math.PI * 2);
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.font = "800 13px -apple-system, Helvetica, Arial";
  ctx.textAlign = "center";
  ctx.fillStyle = color;
  ctx.fillText(label, c[0], c[1] - 0.35 * m - 6);
}

function drawEndMark(t) {
  const last = shots[shots.length - 1];
  if (!last || t < last.landTime) return;
  if (last.error) {
    markSpot(last, t, "#ff5a5a", last.error === "net" ? "NET" : "OUT");
  } else if (last.ending === "winner" || last.ending === "ace" || last.ending === "unreturnable") {
    markSpot(last, t, "#3ddc84", { winner: "WINNER", ace: "ACE", unreturnable: "SERVICE WINNER" }[last.ending]);
  }
}

function drawFaultMark(t) {
  drawEndMark(t);
  const shot = activeFault(t);
  if (!shot) return;
  const [x, y] = shot.to;
  const m = metersToPixels(y);
  const c = P(x, y, 0);
  const pulse = 1 + 0.15 * Math.sin(t * 10);
  ctx.beginPath();
  ctx.ellipse(c[0], c[1], 0.45 * m * pulse, 0.18 * m * pulse, 0, 0, Math.PI * 2);
  ctx.strokeStyle = "#ff5a5a";
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.font = "800 13px -apple-system, Helvetica, Arial";
  ctx.textAlign = "center";
  ctx.fillStyle = "#ff5a5a";
  ctx.fillText(shot.error === "net" ? "NET" : "OUT", c[0], c[1] - 0.35 * m - 6);
}

function drawWinBar(x0, y0, boxW, t) {
  const before = D.win_before[0], after = D.win_after[0];
  const u = t < phase.score ? 0 : Math.min(1, (t - phase.score) / 0.8);
  const p1 = before + (after - before) * ease(u);
  const h = 22;
  roundRect(x0, y0, boxW, h + 8, 8, "rgba(0,0,0,0.78)");
  const inner = boxW - 16;
  const split = x0 + 8 + inner * p1;
  roundRect(x0 + 8, y0 + 4, inner, h, 5, PLAYER_COLORS[1]);
  ctx.save();
  ctx.beginPath();
  ctx.rect(x0 + 8, y0 + 4, Math.max(0, split - x0 - 8), h);
  ctx.clip();
  roundRect(x0 + 8, y0 + 4, inner, h, 5, PLAYER_COLORS[0]);
  ctx.restore();

  const names = D.scoreboard_before.map(r => r.name.split(" ").slice(-1)[0]);
  ctx.font = "700 13px -apple-system, Helvetica, Arial";
  ctx.fillStyle = "#111";
  ctx.textAlign = "left";
  ctx.fillText(`${names[0]} ${Math.round(p1 * 100)}%`, x0 + 16, y0 + 20);
  ctx.textAlign = "right";
  ctx.fillText(`${Math.round((1 - p1) * 100)}% ${names[1]}`, x0 + boxW - 16, y0 + 20);
  ctx.textAlign = "center";
  ctx.fillStyle = "rgba(255,255,255,0.75)";
  ctx.font = "600 10px -apple-system, Helvetica, Arial";
  if (boxW > 300) ctx.fillText("WIN CHANCE", x0 + boxW / 2, y0 + 19);
}

function drawBanner(title, lines, accent, yOffset = 0) {
  const bigFont = compact() ? 20 : 28;
  const smallFont = compact() ? 13 : 15;
  ctx.font = `800 ${bigFont}px -apple-system, Helvetica, Arial`;
  const head = fitText(title, W - 60);
  let width = ctx.measureText(head).width;
  ctx.font = `600 ${smallFont}px -apple-system, Helvetica, Arial`;
  const kept = lines.filter(Boolean);
  const split = compact() && kept.length ? [...kept[0].split(" · "), ...kept.slice(1)] : kept;
  const body = split.map(line => fitText(line, W - 60));
  body.forEach(line => { width = Math.max(width, ctx.measureText(line).width); });
  const w = Math.min(W - 20, Math.max(width, 220) + 44);
  const h = 50 + body.length * (smallFont + 8);
  const y = overlayHeight() + (H - overlayHeight()) / 2 - h / 2 + yOffset;
  roundRect(W / 2 - w / 2, y, w, h, 12, "rgba(0,0,0,0.8)");
  ctx.fillStyle = accent;
  ctx.fillRect(W / 2 - w / 2 + 14, y + 8, w - 28, 3);
  ctx.textAlign = "center";
  ctx.font = `800 ${bigFont}px -apple-system, Helvetica, Arial`;
  ctx.fillText(head, W / 2, y + 22 + bigFont * 0.8);
  ctx.fillStyle = "white";
  ctx.font = `600 ${smallFont}px -apple-system, Helvetica, Arial`;
  body.forEach((line, i) => ctx.fillText(line, W / 2, y + 50 + bigFont * 0.4 + i * (smallFont + 8)));
}

function eventAccent(title) {
  if (title.startsWith("GAME, SET AND MATCH")) return "#ff5a5a";
  if (title.startsWith("SET")) return "#ff9f43";
  if (title.startsWith("BREAK")) return "#ff9f43";
  return "#e8ff3a";
}

function drawOverlay(t) {
  let current = 0;
  contactTimes.forEach((ct, i) => { if (t >= ct) current = i; });

  if (compact()) {
    drawScoreboard(10, 10, W - 20, t);
    drawWinBar(10, 92, W - 20, t);
    if (t >= contactTimes[0] - 0.1 && t < phase.score) drawShotCard(shots[current], 10, 128, W - 20);
  } else {
    drawScoreboard(14, 14, 360, t);
    drawWinBar(14, 100, 360, t);
    if (t >= contactTimes[0] - 0.1 && t < phase.score) drawShotCard(shots[current], W - 394, 14, 380);
  }

  if (D.label_before && t > 0.15 && t < contactTimes[0] - 0.25) {
    drawBanner(D.label_before, [D.prepoint_line], D.label_before.includes("MATCH") ? "#ff5a5a" : "#e8ff3a");
  }
  const fault = activeFault(t);
  if (fault) {
    const words = FAULT_WORDS[fault.error] || "Missed";
    drawBanner("FAULT", [`${words} · Second serve coming`], "#ff9f43");
  }
  if (t >= phase.landing && t < phase.event) {
    drawBanner(D.outcome_banner, [D.winner_banner], "#e8ff3a");
  }
  if (t >= phase.event && D.event) {
    const fade = Math.min(1, (t - phase.event) / 0.3);
    ctx.save();
    ctx.globalAlpha = fade;
    drawBanner(D.event.title, [D.event.subtitle, compact() ? "" : D.chance_line], eventAccent(D.event.title));
    ctx.restore();
  }
}

function draw(t) {
  drawCourt();
  const ball = ballAt(t);
  const far = SIDE.server > 0 ? "server" : "returner";
  const near = far === "server" ? "returner" : "server";
  drawGroundMarks(t);
  drawFaultMark(t);
  drawPlayer(far, t);
  if (ball[1] > 0) drawBall(t);
  drawNet();
  if (ball[1] <= 0) drawBall(t);
  drawPlayer(near, t);
  drawDust(t);
  drawOverlay(t);
}

// ---------- Playback ----------
let time = 0, playing = true, speed = 1, last = null;
const playBtn = document.getElementById("play");

function frame(now) {
  if (last === null) last = now;
  const dt = (now - last) / 1000;
  last = now;
  if (playing) {
    time += dt * speed;
    if (time > phase.finish) { playing = false; playBtn.textContent = "▶ Play"; }
  }
  draw(Math.min(time, phase.finish));
  requestAnimationFrame(frame);
}

playBtn.onclick = () => {
  if (!playing && time >= phase.finish) time = 0;
  playing = !playing;
  playBtn.textContent = playing ? "❚❚ Pause" : "▶ Play";
};
document.getElementById("replay").onclick = () => { time = 0; playing = true; playBtn.textContent = "❚❚ Pause"; };
document.getElementById("speed").onchange = (e) => { speed = parseFloat(e.target.value); };

buildTimeline();
buildPhases();
buildPlayerTracks();
window.addEventListener("resize", resize);
resize();
requestAnimationFrame(frame);
</script>
"""

SURFACE_COLORS = {
    "Hard": ("#3A6EA5", "#4F8A5B"),
    "Clay": ("#C0683F", "#A9572F"),
    "Grass": ("#5C8F3A", "#4C7A30"),
}


def build_html(data, height=470):
    surface, surround = SURFACE_COLORS.get(data.get("surface"), SURFACE_COLORS["Hard"])
    data = {**data, "surface_color": surface, "surround_color": surround}
    safe_json = json.dumps(data).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", safe_json).replace("__HEIGHT__", str(height))


def render_point(data, height=470):
    html = build_html(data, height)
    if hasattr(st, "iframe"):
        st.iframe(html, height="content")
    else:
        components.html(html, height=height + 60)
