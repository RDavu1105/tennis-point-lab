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
let ctx = canvas.getContext("2d");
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
  staticLayer = null;
  frontLayer = null;
}

// ---------- Camera: a simple broadcast-style perspective ----------
// Where the TV camera sits: y meters behind the court's center, h meters up. A venue can set its own,
// measured from a broadcast screenshot.
const CAM = (D.venue && D.venue.camera) || { y: -30, h: 11 };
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
  // A venue measured from a TV screenshot can give the exact frame: the top and bottom of the TV picture
  // in camera units, and the picture's 16:9 shape.
  const frame = D.venue && D.venue.frame;
  if (frame) {
    H = Math.min(CANVAS_HEIGHT, Math.round(W * 9 / 16));
    canvas.height = H * (window.devicePixelRatio || 1);
    canvas.style.height = H + "px";
    ctx.setTransform(window.devicePixelRatio || 1, 0, 0, window.devicePixelRatio || 1, 0, 0);
    view.scale = H / (frame.bottom - frame.top);
    view.offX = W / 2;
    view.offY = -frame.top * view.scale;
    return;
  }
  const pts = [];
  const nearY = (D.venue && D.venue.view_near) || -14;
  for (const x of [-7, 7]) for (const y of [nearY, 13.5]) for (const z of [0, 2.4]) pts.push(raw(x, y, z));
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

// ---------- Stadium, court and net ----------
// Everything that never moves (stands, fans, walls, court, props) is drawn once into a hidden layer
// and copied onto the screen each frame, so a full crowd doesn't slow the replay down.
const VENUE = D.venue || {};
const WALL_X = VENUE.wall_x || 9.2, WALL_Y = VENUE.wall_y || 15;
const WALK = VENUE.walkway || 1.8;          // space between the court walls and the first row of seats
const CROWD = VENUE.crowd || ["#f2f2f2", "#1f2a44", "#c0392b", "#2d6a4f", "#e9c46a", "#264653", "#8d99ae", "#f4a261", "#3a3a3a"];
const SKIN = ["#e8c9a8", "#d9b08c", "#c99a74", "#8d5a3b", "#f1d3b8"];
const HAIR = ["#2b1d14", "#4a3020", "#6b4a2b", "#a07a4a", "#d8c08a", "#8a8a8a", "#cfcfcf", "#1a1a1a"];
const SEAT = VENUE.seat || "#2E5A43";
function seeded(n) { const v = Math.sin(n * 12.9898 + 78.233) * 43758.5453; return v - Math.floor(v); }

function makeFan(n, x, y, z, facing) {
  return { x, y, z, facing,
           empty: seeded(n) < (VENUE.empty_seats || 0.06),
           shirt: CROWD[Math.floor(seeded(n + 0.21) * CROWD.length)],
           skin: SKIN[Math.floor(seeded(n + 0.37) * SKIN.length)],
           hair: HAIR[Math.floor(seeded(n + 0.53) * HAIR.length)],
           hat: seeded(n + 0.71) < (VENUE.hats || 0.12),
           glasses: seeded(n + 0.83) < 0.3,
           lean: (seeded(n + 0.91) - 0.5) * 0.08 };
}

const STANDS = { far: [], left: [], right: [], near: [] };
(function buildStands() {
  let n = 0;
  const farRows = VENUE.far_rows || 13, sideRows = VENUE.side_rows || 7, nearRows = VENUE.near_rows || 0;
  for (let k = 0; k < farRows; k++) {
    const y = WALL_Y + (VENUE.back_walkway || WALK) + 0.45 + k * 0.85, z = (VENUE.far_stand_z || 1.2) + k * 0.55, half = WALL_X + WALK + 1 + k * 0.8;
    const row = [];
    for (let x = -half; x <= half; x += 0.55) row.push(makeFan(++n, x, y, z, "court"));
    STANDS.far.push({ y0: y - 0.45, z0: z, half, fans: row });
  }
  for (const [name, side] of [["left", -1], ["right", 1]]) for (let k = 0; k < sideRows; k++) {
    const x = side * (WALL_X + WALK + 0.4 + k * 0.8), z = 1.0 + k * 0.5, reach = WALL_Y + WALK;
    const row = [];
    for (let y = -reach; y <= reach; y += 0.55) row.push(makeFan(++n, x, y, z, "court"));
    STANDS[name].push({ x0: x - side * 0.4, z0: z, reach, side, fans: row });
  }
  // The stand at the camera end: the TV camera looks over it, so only the first rows show along the
  // bottom of the picture, each row a little lower and bigger.
  const nearFront = VENUE.near_front || (WALL_Y + WALK + 0.45);
  for (let k = 0; k < nearRows; k++) {
    const y = -(nearFront + k * 0.85), z = 1.2 + k * 0.22, half = WALL_X + WALK + 3 + k * 0.8;
    const row = [];
    for (let x = -half; x <= half; x += 0.55) row.push(makeFan(++n, x, y, z, "away"));
    STANDS.near.push({ y0: y + 0.45, z0: z, half, fans: row });
  }
})();

function disc(p, r, color) {
  ctx.beginPath(); ctx.arc(p[0], p[1], Math.max(0.6, r), 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
}

// One seated fan: green seat back, shoulders and shirt, head, hair, sometimes a sun hat or sunglasses.
function drawFan(f) {
  const m = metersToPixels(f.y);
  if (f.facing !== "away") {
    const seatTop = P(f.x, f.y + 0.05, f.z + 0.5);
    ctx.fillStyle = SEAT;
    ctx.fillRect(seatTop[0] - 0.21 * m, seatTop[1], 0.42 * m, 0.42 * m);
  }
  if (f.empty) return;
  const x = f.x + f.lean;
  const shoulders = P(x, f.y, f.z + 0.5), waist = P(x, f.y, f.z + 0.12);
  const w = 0.22 * m;
  ctx.beginPath();
  ctx.moveTo(waist[0] - w * 0.85, waist[1]);
  ctx.lineTo(shoulders[0] - w, shoulders[1] + w * 0.35);
  ctx.quadraticCurveTo(shoulders[0] - w, shoulders[1], shoulders[0] - w * 0.6, shoulders[1]);
  ctx.lineTo(shoulders[0] + w * 0.6, shoulders[1]);
  ctx.quadraticCurveTo(shoulders[0] + w, shoulders[1], shoulders[0] + w, shoulders[1] + w * 0.35);
  ctx.lineTo(waist[0] + w * 0.85, waist[1]);
  ctx.closePath();
  ctx.fillStyle = f.shirt; ctx.fill();
  const head = P(x, f.y, f.z + 0.66), r = 0.105 * m;
  disc(head, r, f.facing === "away" ? f.hair : f.skin);
  if (f.facing !== "away") {
    ctx.beginPath(); ctx.arc(head[0], head[1], Math.max(0.6, r), Math.PI * 1.05, Math.PI * 1.95);
    ctx.fillStyle = f.hair; ctx.fill();
    if (f.glasses && m > 18) { ctx.fillStyle = "#111"; ctx.fillRect(head[0] - r * 0.7, head[1] - r * 0.15, r * 1.4, r * 0.3); }
  }
  if (f.hat) {
    ctx.beginPath(); ctx.ellipse(head[0], head[1] - r * 0.55, r * 1.7, r * 0.45, 0, 0, Math.PI * 2);
    ctx.fillStyle = "#f4efe3"; ctx.fill();
    ctx.beginPath(); ctx.arc(head[0], head[1] - r * 0.6, r * 0.85, Math.PI, 2 * Math.PI); ctx.fill();
  }
}

function drawFarStands() {
  const front = VENUE.stand_front || VENUE.wall || "#1E5B3E";
  for (let k = STANDS.far.length - 1; k >= 0; k--) {
    const t = STANDS.far[k];
    poly([P(-t.half, t.y0, t.z0), P(t.half, t.y0, t.z0), P(t.half, t.y0 + 0.85, t.z0 + 0.55), P(-t.half, t.y0 + 0.85, t.z0 + 0.55)], SEAT);
    poly([P(-t.half, t.y0, t.z0 - 0.55), P(t.half, t.y0, t.z0 - 0.55), P(t.half, t.y0, t.z0), P(-t.half, t.y0, t.z0)], "rgba(0,0,0,0.25)");
    t.fans.forEach(drawFan);
  }
  // stairs between seating blocks
  for (const x of VENUE.aisles || []) {
    const top = STANDS.far[STANDS.far.length - 1];
    poly([P(x - 0.5, WALL_Y + (VENUE.back_walkway || WALK), VENUE.far_stand_z || 1.2), P(x + 0.5, WALL_Y + (VENUE.back_walkway || WALK), VENUE.far_stand_z || 1.2), P(x + 0.5, top.y0 + 0.85, top.z0 + 0.55), P(x - 0.5, top.y0 + 0.85, top.z0 + 0.55)], VENUE.stairs || "#c9c4b8");
  }
  const y = WALL_Y + (VENUE.back_walkway || WALK), half = WALL_X + WALK + 1, fz = VENUE.far_stand_z || 1.2;
  poly([P(-half, y, 0), P(half, y, 0), P(half, y, fz), P(-half, y, fz)], front);
}

function drawSideStands() {
  const front = VENUE.stand_front || VENUE.wall || "#1E5B3E";
  for (const name of ["left", "right"]) {
    const rows = STANDS[name];
    for (let k = rows.length - 1; k >= 0; k--) {
      const t = rows[k], s = t.side;
      poly([P(t.x0, -t.reach, t.z0), P(t.x0, t.reach, t.z0), P(t.x0 + s * 0.8, t.reach, t.z0 + 0.5), P(t.x0 + s * 0.8, -t.reach, t.z0 + 0.5)], SEAT);
      [...t.fans].sort((a, b) => b.y - a.y).forEach(drawFan);
    }
    const s = rows.length ? rows[0].side : (name === "left" ? -1 : 1), x = s * (WALL_X + WALK), reach = WALL_Y + WALK;
    poly([P(x, -reach, 0), P(x, reach, 0), P(x, reach, 1.0), P(x, -reach, 1.0)], front);
  }
}

function drawNearStands() {
  for (const t of STANDS.near) {
    if (t === STANDS.near[0]) {
      // low green wall in front of the first row
      const yw = t.y0 + 0.3, half = t.half;
      poly([P(-half, yw, 0), P(half, yw, 0), P(half, yw, 1.05), P(-half, yw, 1.05)], VENUE.stand_front || VENUE.wall || "#1E5B3E");
      line(P(-half, yw, 1.05), P(half, yw, 1.05), "rgba(255,255,255,0.25)", 1);
    }
    poly([P(-t.half, t.y0, t.z0), P(t.half, t.y0, t.z0), P(t.half, t.y0 - 0.85, t.z0 + 0.22), P(-t.half, t.y0 - 0.85, t.z0 + 0.22)], SEAT);
    poly([P(-t.half, t.y0 - 0.85, t.z0 + 0.22), P(t.half, t.y0 - 0.85, t.z0 + 0.22), P(t.half, t.y0 - 0.85, -2), P(-t.half, t.y0 - 0.85, -2)], shade(SEAT, -0.1));
    t.fans.forEach(drawFan);
  }
}

// Low boards around the court, tilted back like the real ones. The real boards carry sponsors; ours are plain.
function drawBoards() {
  const wall = VENUE.wall || "#2D4A3A", edge = "rgba(255,255,255,0.18)";
  const tilt = 0.35, h = VENUE.board_height || 0.9;
  for (const s of [-1, 1]) {
    poly([P(s * WALL_X, -WALL_Y, 0), P(s * WALL_X, WALL_Y, 0), P(s * (WALL_X + tilt), WALL_Y, h), P(s * (WALL_X + tilt), -WALL_Y, h)], wall);
    line(P(s * (WALL_X + tilt), -WALL_Y, h), P(s * (WALL_X + tilt), WALL_Y, h), edge, 1);
    for (let y = -WALL_Y + 2.4; y < WALL_Y; y += 2.4) line(P(s * WALL_X, y, 0.03), P(s * (WALL_X + tilt), y, h - 0.03), "rgba(0,0,0,0.3)", 1);
  }
  const backH = VENUE.back_wall_height || h + 0.2;
  poly([P(-WALL_X, WALL_Y, 0), P(WALL_X, WALL_Y, 0), P(WALL_X, WALL_Y + 0.1, backH), P(-WALL_X, WALL_Y + 0.1, backH)], wall);
  line(P(-WALL_X, WALL_Y + 0.1, backH), P(WALL_X, WALL_Y + 0.1, backH), edge, 1);
  line(P(-WALL_X, WALL_Y + 0.02, 0.12), P(WALL_X, WALL_Y + 0.02, 0.12), "rgba(0,0,0,0.25)", 2);
  for (let x = -WALL_X + 2.6; x < WALL_X; x += 2.6) line(P(x, WALL_Y, 0.03), P(x, WALL_Y + 0.1, backH - 0.03), "rgba(0,0,0,0.3)", 1);
}

// The clay itself: a little uneven, darker and scuffed where players stand behind the baselines,
// with faint sweep marks from the drag mats.
function drawSurfaceTexture() {
  if (D.surface !== "Clay") return;
  for (let i = 0; i < 260; i++) {
    const x = (seeded(i + 0.1) * 2 - 1) * WALL_X, y = (seeded(i + 0.2) * 2 - 1) * WALL_Y;
    const c = P(x, y, 0), m = metersToPixels(y), r = (0.4 + seeded(i + 0.3) * 1.4);
    ctx.beginPath(); ctx.ellipse(c[0], c[1], r * m, r * m * 0.45, 0, 0, Math.PI * 2);
    ctx.fillStyle = seeded(i + 0.4) < 0.5 ? "rgba(110,50,22,0.06)" : "rgba(255,222,190,0.05)";
    ctx.fill();
  }
  for (const end of [-1, 1]) {
    for (let k = 0; k < 4; k++) {
      const c = P(0, end * (13.0 + k * 0.3), 0), m = metersToPixels(end * 13);
      ctx.beginPath(); ctx.ellipse(c[0], c[1], (4.5 - k * 0.7) * m, (1.3 - k * 0.2) * m * 0.5, 0, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(105,45,20,0.07)"; ctx.fill();
    }
  }
  ctx.save();
  for (let k = 1; k < 9; k++) {
    const r = k * 1.6;
    ctx.beginPath();
    for (let a = -1.2; a <= 1.2; a += 0.1) { const p = P(Math.sin(a) * r, -WALL_Y + Math.cos(a) * r * 0.6 + 2, 0); a === -1.2 ? ctx.moveTo(...p) : ctx.lineTo(...p); }
    ctx.strokeStyle = "rgba(255,230,205,0.05)"; ctx.lineWidth = 2; ctx.stroke();
  }
  ctx.restore();
}

// ---------- Props: everything around the court that makes it look like the real venue ----------
function box(x, y, w, d, h, color, z = 0) {
  const top = [P(x - w / 2, y - d / 2, z + h), P(x + w / 2, y - d / 2, z + h), P(x + w / 2, y + d / 2, z + h), P(x - w / 2, y + d / 2, z + h)];
  poly([P(x - w / 2, y - d / 2, z), P(x + w / 2, y - d / 2, z), P(x + w / 2, y - d / 2, z + h), P(x - w / 2, y - d / 2, z + h)], color);
  const sideX = x > 0 ? x - w / 2 : x + w / 2;
  poly([P(sideX, y - d / 2, z), P(sideX, y + d / 2, z), P(sideX, y + d / 2, z + h), P(sideX, y - d / 2, z + h)], shade(color, -0.18));
  poly(top, shade(color, 0.12));
}

function shade(hex, amount) {
  const n = parseInt(hex.slice(1), 16);
  const f = v => Math.max(0, Math.min(255, Math.round(v + amount * 255)));
  return `rgb(${f(n >> 16)}, ${f((n >> 8) & 255)}, ${f(n & 255)})`;
}

function sphere(x, y, z, r, color, checker) {
  const c = P(x, y, z), rp = r * metersToPixels(y);
  const g = ctx.createRadialGradient(c[0] - rp * 0.35, c[1] - rp * 0.35, rp * 0.1, c[0], c[1], rp);
  g.addColorStop(0, shade(color, 0.25)); g.addColorStop(1, shade(color, -0.15));
  disc(c, rp, g);
  if (checker) {
    ctx.save(); ctx.beginPath(); ctx.arc(c[0], c[1], rp, 0, Math.PI * 2); ctx.clip();
    ctx.fillStyle = checker;
    const cell = rp / 2;
    for (let i = -2; i < 2; i++) for (let j = -2; j < 2; j++) if ((i + j) % 2 === 0) ctx.fillRect(c[0] + i * cell, c[1] + j * cell, cell, cell);
    ctx.restore();
  }
}

// A person around the court. Options:
//   pose: "stand" | "sit" | "kneel"   facing: direction they look along x (-1 = toward the left, 1 = right)
//   hair, cap (color), headphones, skin, z (height of what they stand or sit on), stripes (shoulder stripes)
// Soft shadow on the ground under an object (overcast day, so it's faint and close).
function groundShadow(x, y, w, d) {
  const c = P(x + 0.05, y + 0.05, 0), m = metersToPixels(y);
  ctx.beginPath(); ctx.ellipse(c[0], c[1], (w / 2 + 0.12) * m, (d / 2 + 0.08) * m * 0.45, 0, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(40, 20, 10, 0.22)"; ctx.fill();
}

// A round post, like the ones the giant tennis balls sit on.
function roundPost(x, y, r, h, color) {
  const m = metersToPixels(y);
  const left = P(x - r, y, 0), right = P(x + r, y, 0), topL = P(x - r, y, h);
  const g = ctx.createLinearGradient(left[0], 0, right[0], 0);
  g.addColorStop(0, shade(color, -0.08)); g.addColorStop(0.4, shade(color, 0.1)); g.addColorStop(1, shade(color, -0.14));
  ctx.fillStyle = g;
  ctx.fillRect(left[0], topL[1], right[0] - left[0], left[1] - topL[1]);
  const top = P(x, y, h);
  ctx.beginPath(); ctx.ellipse(top[0], top[1], r * m, r * m * 0.35, 0, 0, Math.PI * 2); ctx.fillStyle = shade(color, 0.12); ctx.fill();
  ctx.beginPath(); ctx.ellipse(left[0] + (right[0] - left[0]) / 2, left[1], r * m, r * m * 0.35, 0, 0, Math.PI); ctx.fillStyle = g; ctx.fill();
}

function person(x, y, shirt, pants, opts = {}) {
  const m = metersToPixels(y);
  const z0 = opts.z || 0, pose = opts.pose || (opts.seated ? "sit" : "stand");
  const face = opts.facing || (x > 0 ? -1 : 1);
  const skin = opts.skin || "#e3bf9c";
  const shoes = opts.shoes || "#f2f2f2";
  let hip;
  if (pose === "stand") {
    hip = z0 + 0.9;
    for (const dx of [-0.09, 0.09]) {
      line(P(x + dx, y, hip), P(x + dx, y, z0 + 0.08), pants, 0.12 * m);
      line(P(x + dx, y, z0 + 0.08), P(x + dx + face * 0.06, y, z0 + 0.02), shoes, 0.09 * m);
    }
  } else if (pose === "sit") {
    hip = z0 + 0.48;
    for (const dy of [-0.08, 0.08]) {
      const knee = [x + face * 0.42, y + dy, hip];
      line(P(x, y + dy, hip), P(...knee), pants, 0.13 * m);
      line(P(...knee), P(knee[0] + face * 0.05, y + dy, z0 + 0.05), pants, 0.11 * m);
      line(P(knee[0] + face * 0.05, y + dy, z0 + 0.04), P(knee[0] + face * 0.17, y + dy, z0 + 0.02), shoes, 0.08 * m);
    }
  } else {
    // kneeling on one knee, the other foot planted in front
    hip = z0 + 0.55;
    line(P(x, y, hip), P(x + face * 0.05, y - 0.08, z0 + 0.06), pants, 0.12 * m);
    line(P(x + face * 0.05, y - 0.08, z0 + 0.06), P(x - face * 0.3, y - 0.08, z0 + 0.04), pants, 0.1 * m);
    line(P(x, y + 0.08, hip), P(x + face * 0.4, y + 0.08, z0 + 0.45), pants, 0.12 * m);
    line(P(x + face * 0.4, y + 0.08, z0 + 0.45), P(x + face * 0.42, y + 0.08, z0 + 0.03), pants, 0.1 * m);
    line(P(x + face * 0.42, y + 0.08, z0 + 0.03), P(x + face * 0.55, y + 0.08, z0 + 0.02), shoes, 0.08 * m);
  }
  const top = hip + (pose === "kneel" ? 0.5 : 0.55);
  poly([P(x - 0.21, y, top), P(x + 0.21, y, top), P(x + 0.18, y, hip), P(x - 0.18, y, hip)], shirt);
  if (opts.stripes) for (const s of [-1, 1]) line(P(x + s * 0.2, y, top - 0.02), P(x + s * 0.17, y, top - 0.2), opts.stripes, 0.03 * m);
  // arms
  for (const s of [-1, 1]) line(P(x + s * 0.2, y, top - 0.04), P(x + s * 0.22 + face * 0.08, y, hip + 0.05), shirt, 0.08 * m);
  const head = P(x, y, top + 0.15), r = 0.105 * m;
  disc(head, r, skin);
  ctx.beginPath(); ctx.arc(head[0], head[1], Math.max(0.6, r), Math.PI * 1.0, Math.PI * 2.0);
  ctx.fillStyle = opts.hair || "#2b1d14"; ctx.fill();
  if (opts.cap) {
    ctx.beginPath(); ctx.arc(head[0], head[1] - r * 0.1, r * 1.02, Math.PI, 2 * Math.PI); ctx.fillStyle = opts.cap; ctx.fill();
    line([head[0], head[1] - r * 0.1], [head[0] + face * r * 1.6, head[1] - r * 0.05], opts.cap, Math.max(1, 0.035 * m));
  }
  if (opts.headphones) {
    ctx.beginPath(); ctx.arc(head[0], head[1] - r * 0.1, r * 1.15, Math.PI * 1.05, Math.PI * 1.95);
    ctx.strokeStyle = "#111"; ctx.lineWidth = Math.max(1, 0.025 * m); ctx.stroke();
    disc([head[0] - face * r * 0.2, head[1] + r * 0.1], r * 0.45, "#111");
  }
  return { head: [x, y, top + 0.15], hip, top };
}

// A broadcast camera on a tripod with its operator (cap and headphones), pointing at the court.
// A broadcast camera on a tripod with its operator (cap and headphones). By default it points at the
// middle of the court; a prop can aim it somewhere else with aim: [x, y].
function tvCamera(x, y, kit, z = 0, aim = [0, 0]) {
  const m = metersToPixels(y);
  let ux = aim[0] - x, uy = aim[1] - y;
  const len = Math.hypot(ux, uy) || 1; ux /= len; uy /= len;
  const head = [x + ux * 0.45, y + uy * 0.45];
  for (const [dx, dy] of [[-0.3, -0.2], [0.3, -0.2], [0, 0.32]]) line(P(head[0], head[1], z + 1.1), P(head[0] + dx, head[1] + dy, z), "#7d8288", 0.04 * m);
  // camera body and lens, pointing along the aim
  line(P(head[0] - ux * 0.3, head[1] - uy * 0.3, z + 1.28), P(head[0] + ux * 0.35, head[1] + uy * 0.35, z + 1.28), "#5f656c", 0.3 * m);
  line(P(head[0] + ux * 0.35, head[1] + uy * 0.35, z + 1.28), P(head[0] + ux * 0.75, head[1] + uy * 0.75, z + 1.27), "#2f3236", 0.16 * m);
  person(x - ux * 0.15, y - uy * 0.15, kit.shirt, kit.pants,
         { z, cap: kit.cap, headphones: true, hair: "#3a2a1c", facing: Math.sign(ux) || 1 });
}

function drawProps(outside) {
  for (const p of (VENUE.props || []).filter(p => !!p.outside === outside).sort((a, b) => (b.y || 0) - (a.y || 0))) {
    if (["box", "cooler", "bench", "table"].includes(p.type) && !p.z) groundShadow(p.x, p.y, p.w || 0.7, p.d || p.length || 0.7);
    if (p.type === "sphere" && p.post) groundShadow(p.x, p.y, 0.5, 0.5);
    if (p.type === "box") box(p.x, p.y, p.w, p.d, p.h, p.color, p.z || 0);
    else if (p.type === "tarp") poly([P(p.x0, p.y0, 0.01), P(p.x1, p.y0, 0.01), P(p.x1, p.y1, 0.01), P(p.x0, p.y1, 0.01)], p.color);
    else if (p.type === "table") { box(p.x, p.y, p.w || 1.2, p.d || 0.7, 0.75, p.color || "#c0182a"); }
    else if (p.type === "sphere") {
      if (p.post) roundPost(p.x, p.y, p.post_r || 0.24, p.stand_h, p.post);
      else if (p.stand) box(p.x, p.y, p.stand_w || p.r * 2.4, p.stand_w || p.r * 2.4, p.stand_h || 0.5, p.stand);
      sphere(p.x, p.y, (p.stand_h || 0) + p.r * 0.92, p.r, p.color, p.checker);
      if (p.seam) {
        // the curved seam of a tennis ball
        const c = P(p.x, p.y, (p.stand_h || 0) + p.r * 0.92), rp = p.r * metersToPixels(p.y);
        ctx.save(); ctx.beginPath(); ctx.arc(c[0], c[1], rp, 0, Math.PI * 2); ctx.clip();
        ctx.strokeStyle = "rgba(255,255,255,0.85)"; ctx.lineWidth = Math.max(1, rp * 0.08);
        ctx.beginPath(); ctx.arc(c[0] - rp * 1.05, c[1], rp * 0.75, -0.9, 0.9); ctx.stroke();
        ctx.beginPath(); ctx.arc(c[0] + rp * 1.05, c[1], rp * 0.75, Math.PI - 0.9, Math.PI + 0.9); ctx.stroke();
        ctx.restore();
      }
    } else if (p.type === "cooler") {
      const w = p.w || 0.7, d = p.d || 0.6, h = p.h || 0.8;
      box(p.x, p.y, w, d, h, p.color || "#1E6B45");
      box(p.x, p.y, w + 0.04, d + 0.04, 0.1, p.lid || "#2C3B36", h);
      line(P(p.x - w / 2, p.y - d / 2 - 0.02, h - 0.05), P(p.x + w / 2, p.y - d / 2 - 0.02, h - 0.05), p.band || "#f2f2f2", Math.max(1, 0.05 * metersToPixels(p.y)));
    } else if (p.type === "standing") person(p.x, p.y, p.shirt, p.pants || "#1b1b1b", { hair: p.hair, cap: p.cap, stripes: p.stripes, shoes: p.shoes });
    else if (p.type === "camera") { box(p.x, p.y, 1.4, 1.4, 1.1, "#2b2b2b"); tvCamera(p.x, p.y, p.kit || { shirt: "#1f2a44", pants: "#1b1b1b", cap: "#1f2a44" }, 1.1, p.aim); }
    else if (p.type === "tv_camera") tvCamera(p.x, p.y, p.kit || { shirt: "#1f2a44", pants: "#1b1b1b", cap: "#1f2a44" }, 0, p.aim);
    else if (p.type === "photographers") {
      for (let y = p.from, i = 0; y <= p.to; y += 0.7, i++) {
        const face = p.x > 0 ? -1 : 1, px = p.x + (seeded(i + 4.4) - 0.5) * 0.35;
        const who = person(px, y, seeded(i + 2.2) < 0.75 ? "#1f2633" : "#4b5260", "#22252b",
                           { pose: "sit", z: 0.0, facing: face, hair: HAIR[Math.floor(seeded(i + 6.1) * HAIR.length)],
                             cap: seeded(i + 8.3) < 0.4 ? "#1f2633" : null });
        const h = who.head;
        // long white telephoto lens pointing at the court
        line(P(h[0] + face * 0.05, y - 0.05, h[2] - 0.08), P(h[0] + face * 0.6, y - 0.1, h[2] - 0.12), p.lens || "#ecebe6", 0.11 * metersToPixels(y));
      }
    } else if (p.type === "clock") {
      // green box on the ground: round clock face on the left, amber time on the right
      const w = p.w || 1.6, hgt = p.h || 1.1, front = p.y - 0.16;
      box(p.x, p.y, w, 0.3, hgt, p.color || "#1E5B3E");
      const face = P(p.x - w * 0.27, front, hgt * 0.55), r = 0.3 * metersToPixels(p.y);
      disc(face, r, "#f7f5ef");
      ctx.strokeStyle = "#8a7a4a"; ctx.lineWidth = Math.max(1, r * 0.12); ctx.beginPath(); ctx.arc(face[0], face[1], r, 0, Math.PI * 2); ctx.stroke();
      line(face, [face[0], face[1] - r * 0.7], "#222", 1.4); line(face, [face[0] + r * 0.45, face[1] + r * 0.1], "#222", 1.4);
      const digits = P(p.x + w * 0.22, front, hgt * 0.3), dm = metersToPixels(p.y);
      ctx.save(); ctx.font = `800 ${Math.max(6, 0.36 * dm)}px -apple-system, Helvetica, Arial`; ctx.textAlign = "center";
      ctx.fillStyle = "#d9a520"; ctx.fillText(p.text || "--:--", digits[0], digits[1]); ctx.restore();
    } else if (p.type === "bench") {
      // player bench running parallel to the sidelines, facing the court: seat, backrest on the outer side,
      // a tennis bag lying on it, folded towels, and a racket leaning on the square end facing the camera
      const len = p.length || 1.4, x = p.x, y = p.y, out = x > 0 ? 1 : -1, color = p.color || "#1E6B45";
      box(x + out * 0.26, y, 0.12, len, 0.95, shade(color, -0.06));
      box(x, y, 0.55, len, 0.45, color);
      line(P(x - out * 0.27, y - len / 2, 0.45), P(x - out * 0.27, y + len / 2, 0.45), "rgba(255,255,255,0.3)", 1);
      if (p.bag) {
        box(x, y + 0.2, 0.34, 0.95, 0.3, p.bag, 0.45);
        line(P(x - out * 0.17, y - 0.25, 0.62), P(x - out * 0.17, y + 0.65, 0.62), shade(p.bag, 0.25), Math.max(1, 0.02 * metersToPixels(y)));
      }
      if (p.towel) for (let k = 0; k < 3; k++) box(x, y - len / 2 + 0.25, 0.32, 0.3, 0.035, p.towel, 0.45 + k * 0.04);
      if (p.racket) {
        const end = y - len / 2;
        drawRacket(P(x - 0.05, end - 0.32, 0.02), P(x - 0.04, end - 0.24, 0.24), P(x - 0.02, end - 0.12, 0.5),
                   P(x - 0.01, end - 0.04, 0.68), metersToPixels(end), p.racket);
      }
    }
  }
}

// The chair umpire's chair: ladder up the court side, a hood over the seat, a tall front panel, and the
// umpire sitting in it. Ball kids kneel on one knee beside it.
function drawOfficials() {
  const side = VENUE.umpire_side === "right" ? 1 : -1;
  const x = side * (VENUE.umpire_x || Math.min(7.9, WALL_X - 1.0));
  const chair = VENUE.chair || "#2b2b2b";
  const m0 = metersToPixels(0);
  const seatZ = 1.85;
  const kid = VENUE.ball_kid || "#1f2a44";
  const kidOpts = { cap: VENUE.ball_kid_cap, stripes: VENUE.ball_kid_stripes, hair: "#3a2a1c" };
  const chairKids = (VENUE.chair_kids || []).map(([kx, ky]) => [side * kx, ky]);
  // ball kids farther from the camera than the chair go first, so the chair is drawn in front of them
  for (const [kx, ky] of chairKids.filter(k => k[1] > 0.5)) person(kx, ky, kid, VENUE.ball_kid_shorts || "#1b1b1b", { ...kidOpts, pose: "kneel", facing: -side });

  groundShadow(x, 0, 1.1, 1.0);
  // back legs and the two poles holding the hood
  for (const dy of [-0.3, 0.35]) line(P(x + side * 0.3, dy, 0), P(x + side * 0.2, dy, seatZ), shade(chair, -0.15), Math.max(1.5, 0.06 * m0));
  for (const dy of [-0.35, 0.35]) line(P(x + side * 0.36, dy, seatZ), P(x + side * 0.36, dy, seatZ + 1.5), shade(chair, -0.2), Math.max(1.2, 0.03 * m0));
  // ladder up the court side, with wide green steps
  const bottom = x - side * 0.75, upper = x - side * 0.25;
  for (const dy of [-0.4, 0.14]) line(P(bottom, dy, 0), P(upper, dy, seatZ), chair, Math.max(1.5, 0.05 * m0));
  for (let k = 1; k <= 5; k++) {
    const u = k / 6, lx = lerp(bottom, upper, u);
    poly([P(lx - side * 0.09, -0.4, seatZ * u), P(lx + side * 0.09, -0.4, seatZ * u), P(lx + side * 0.09, 0.14, seatZ * u), P(lx - side * 0.09, 0.14, seatZ * u)], shade(chair, 0.08));
  }
  box(x, 0, 0.8, 0.85, 0.1, chair, seatZ);
  // the umpire, facing the court, with a small screen on an arm in front
  person(x + side * 0.08, 0.0, VENUE.umpire_shirt || "#1f2a44", VENUE.umpire_pants || "#c9b99a",
         { z: seatZ + 0.1, pose: "sit", facing: -side, hair: VENUE.umpire_hair || "#2b1d14", shoes: "#1b1b1b" });
  line(P(x - side * 0.15, -0.2, seatZ + 0.1), P(x - side * 0.4, -0.2, seatZ + 0.55), "#333", Math.max(1, 0.02 * m0));
  box(x - side * 0.42, -0.2, 0.06, 0.3, 0.22, "#222", seatZ + 0.5);
  // thin, light canopy over the seat
  const hood = VENUE.hood || chair;
  poly([P(x - side * 0.3, -0.55, seatZ + 1.45), P(x + side * 0.45, -0.55, seatZ + 1.55), P(x + side * 0.45, 0.5, seatZ + 1.55), P(x - side * 0.3, 0.5, seatZ + 1.45)],
       hood, "rgba(255,255,255,0.45)", 1);
  line(P(x - side * 0.3, -0.55, seatZ + 1.45), P(x - side * 0.3, 0.5, seatZ + 1.45), shade(hood, -0.2), Math.max(1.5, 0.04 * m0));
  // tall front panel facing the camera (a sponsor panel on the real chair, left plain)
  const fy = -0.45;
  poly([P(x - side * 0.05, fy, 0.2), P(x + side * 0.45, fy, 0.2), P(x + side * 0.45, fy, seatZ + 0.05), P(x - side * 0.05, fy, seatZ + 0.05)],
       shade(chair, -0.04), "rgba(255,255,255,0.75)", 1.2);

  for (const [kx, ky] of chairKids.filter(k => k[1] <= 0.5)) person(kx, ky, kid, VENUE.ball_kid_shorts || "#1b1b1b", { ...kidOpts, pose: "kneel", facing: -side });
  for (const [kx, ky] of VENUE.net_kids || [[-6.8, 1.6], [6.8, -1.6]]) person(kx, ky, kid, VENUE.ball_kid_shorts || "#1b1b1b", { ...kidOpts, pose: "kneel" });
  for (const [kx, ky] of VENUE.back_kids || [[-7.4, WALL_Y - 1.1], [7.4, WALL_Y - 1.1]]) person(kx, ky, kid, VENUE.ball_kid_shorts || "#1b1b1b", { ...kidOpts, facing: kx > 0 ? -1 : 1 });
}

// Writing painted flat on the court: upright letters (never slanted), each line stretched to the same
// width so the first and last letters of every line line up, like MONTE over CARLO.
function groundText(lines, cx, cy, width, color, stretch = 1, gap = 0.18) {
  const c = P(cx, cy, 0);
  const m = metersToPixels(cy);
  const squash = (P(cx, cy - 0.5, 0)[1] - P(cx, cy + 0.5, 0)[1]) / m;
  const font = size => `normal 900 ${size}px "Arial Black", "Helvetica Neue", Helvetica, Arial, sans-serif`;
  ctx.save();
  ctx.translate(c[0], c[1]);
  ctx.scale(m, m * squash * stretch);
  const size = 1;
  ctx.font = font(size);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = color;
  const cap = 0.72 * size;                       // height of a capital letter
  const block = lines.length * cap + (lines.length - 1) * gap * cap;
  lines.forEach((text, i) => {
    // Use the painted edges of the letters (not the font's spacing box), so the M and the C line up exactly.
    const box = ctx.measureText(text);
    const inkLeft = box.actualBoundingBoxLeft || 0;
    const ink = (box.actualBoundingBoxRight || box.width) + inkLeft;
    const baseline = -block / 2 + cap + i * cap * (1 + gap);
    ctx.save();
    ctx.translate(-width / 2, baseline);
    ctx.scale(width / ink, 1);
    ctx.fillText(text, inkLeft, 0);
    ctx.restore();
  });
  ctx.restore();
}

function drawCourtText() {
  for (const item of VENUE.court_text || []) {
    for (const [x, y] of item.spots || []) groundText(item.lines, x, y, item.width || 1.7, item.color || "#ffffff", item.stretch || 1, item.gap ?? 0.18);
  }
}

function drawStatic() {
  const horizonFill = VENUE.sky || "#20252c";
  ctx.fillStyle = horizonFill; ctx.fillRect(0, 0, W, H);
  // ground beyond the walls (walkways around the court)
  const gx = WALL_X + WALK + 0.01, gy = WALL_Y + WALK + 0.01;
  poly([P(-gx, -gy), P(gx, -gy), P(gx, gy), P(-gx, gy)], VENUE.walkway_color || shade(D.surround_color, -0.06));
  drawFarStands();
  drawSideStands();
  drawProps(true);
  drawBoards();
  poly([P(-WALL_X, -WALL_Y), P(WALL_X, -WALL_Y), P(WALL_X, WALL_Y), P(-WALL_X, WALL_Y)], D.surround_color);
  poly([P(-5.485, -11.885), P(5.485, -11.885), P(5.485, 11.885), P(-5.485, 11.885)], D.surface_color);
  drawSurfaceTexture();
  const L = 11.885, S = 4.115, Dd = 5.485, SV = 6.4;
  const w = 2, white = VENUE.lines || "rgba(255,255,255,0.92)";
  line(P(-Dd, -L), P(Dd, -L), white, w); line(P(-Dd, L), P(Dd, L), white, w);
  line(P(-Dd, -L), P(-Dd, L), white, w); line(P(Dd, -L), P(Dd, L), white, w);
  line(P(-S, -L), P(-S, L), white, w); line(P(S, -L), P(S, L), white, w);
  line(P(-S, -SV), P(S, -SV), white, w); line(P(-S, SV), P(S, SV), white, w);
  line(P(0, -SV), P(0, SV), white, w);
  line(P(0, -L), P(0, -L + 0.25), white, w); line(P(0, L), P(0, L - 0.25), white, w);
  drawCourtText();
  drawProps(false);
  drawOfficials();
}

let staticLayer = null, frontLayer = null;
function buildLayer(paint) {
  const ratio = window.devicePixelRatio || 1;
  const layer = document.createElement("canvas");
  layer.width = Math.max(1, Math.round(W * ratio)); layer.height = Math.max(1, Math.round(H * ratio));
  const saved = ctx;
  ctx = layer.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  paint();
  ctx = saved;
  return layer;
}
function blit(layer) {
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(layer, 0, 0); ctx.restore();
}

function drawCourt() {
  if (!staticLayer) staticLayer = buildLayer(drawStatic);
  blit(staticLayer);
}

// The first rows of the stand nearest the camera, drawn over everything like on TV.
function drawFront() {
  if (!STANDS.near.length) return;
  if (!frontLayer) frontLayer = buildLayer(drawNearStands);
  blit(frontLayer);
}

function drawNet() {
  const h = 0.914, post = 6.4;
  const net = VENUE.net || {};
  poly([P(-post, 0, 0), P(post, 0, 0), P(post, 0, h + 0.07), P(0, 0, h), P(-post, 0, h + 0.07)], "rgba(25,25,25,0.6)");
  for (let x = -post; x <= post; x += 0.3) line(P(x, 0, 0), P(x, 0, h + 0.07 * Math.abs(x) / post), "rgba(255,255,255,0.1)", 1);
  for (let z = 0.15; z < h; z += 0.15) line(P(-post, 0, z), P(post, 0, z), "rgba(255,255,255,0.08)", 1);
  // panels near each post (a sponsor panel on the real net, drawn plain)
  if (net.panel) {
    for (const s of [-1, 1]) {
      const a = s * 5.3, b = s * 6.3;
      const zTop = t => h + 0.07 * (Math.abs(t) / post) - 0.04;
      poly([P(a, 0, 0.42), P(b, 0, 0.42), P(b, 0, zTop(b)), P(a, 0, zTop(a))], net.panel, "rgba(255,255,255,0.85)", 1.2);
    }
  }
  line(P(0, 0, 0), P(0, 0, h), "rgba(255,255,255,0.9)", Math.max(2, 0.05 * metersToPixels(0)));
  line(P(-post, 0, h + 0.07), P(0, 0, h), "white", 3);
  line(P(0, 0, h), P(post, 0, h + 0.07), "white", 3);
  const postColor = net.posts || "#cccccc";
  for (const s of [-1, 1]) {
    line(P(s * post, 0, 0), P(s * post, 0, 1.07), postColor, Math.max(3, 0.07 * metersToPixels(0)));
    disc(P(s * post, 0, 1.08), 0.05 * metersToPixels(0), "#f2f2f2");
  }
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

// Shirt in the kit's colors: solid, stripes, a color block, or a gradient. No logos.
function drawShirt(x, y, hip, color, kit) {
  const body = [P(x - 0.24, y, hip + 0.58), P(x + 0.24, y, hip + 0.58), P(x + 0.2, y, hip + 0.02), P(x - 0.2, y, hip + 0.02)];
  const accent = kit.shirt_accent || color;
  if (kit.pattern === "gradient") {
    const g = ctx.createLinearGradient(0, body[0][1], 0, body[2][1]);
    g.addColorStop(0, color); g.addColorStop(1, accent);
    poly(body, g);
    return;
  }
  poly(body, color);
  if (kit.pattern === "stripes") {
    for (const z of [0.16, 0.3, 0.44]) {
      poly([P(x - 0.23, y, hip + z + 0.04), P(x + 0.23, y, hip + z + 0.04), P(x + 0.22, y, hip + z), P(x - 0.22, y, hip + z)], accent);
    }
  } else if (kit.pattern === "block") {
    poly([P(x - 0.22, y, hip + 0.3), P(x + 0.22, y, hip + 0.3), P(x + 0.2, y, hip + 0.02), P(x - 0.2, y, hip + 0.02)], accent);
  }
  // collar
  line(P(x - 0.07, y, hip + 0.58), P(x + 0.07, y, hip + 0.58), accent, 0.04 * metersToPixels(y));
}

function drawFeet(x, y, lift, m, kit, sliding) {
  if (sliding && sliding.amount > 0.3) return;
  for (const dx of [-0.15, 0.15]) {
    const f = P(x + dx, y, lift);
    ctx.beginPath();
    ctx.ellipse(f[0], f[1], 0.09 * m, 0.045 * m, 0, 0, Math.PI * 2);
    ctx.fillStyle = kit.shoes || "#ffffff";
    ctx.fill();
  }
}

function drawHeadwear(head, m, kit) {
  const color = kit.headwear_color || "#ffffff";
  if (kit.headwear === "cap") {
    ctx.beginPath();
    ctx.arc(head[0], head[1], 0.135 * m, Math.PI, 2 * Math.PI);
    ctx.fillStyle = color; ctx.fill();
    line([head[0] - 0.02 * m, head[1]], [head[0] + 0.2 * m, head[1] + 0.01 * m], color, 0.04 * m);
  } else if (kit.headwear === "headband" || kit.headwear === "bandana") {
    line([head[0] - 0.13 * m, head[1] - 0.05 * m], [head[0] + 0.13 * m, head[1] - 0.05 * m], color, 0.05 * m);
  }
}

// A racket design, written as sections around the frame, measured from the tip (0) going round to 1:
//   "0-0.2:#F2D21B; 0.2-0.3:#111111; 0.3-0.32:#FFFFFF:thin; throat:#111111; grip:#FFFFFF"
// ":thin" draws a pinstripe on top of the frame instead of a full-width section.
function parseDesign(text) {
  const design = { sections: [], throat: null, grip: null };
  for (const part of (text || "").split(";").map(p => p.trim()).filter(Boolean)) {
    const bits = part.split(":").map(b => b.trim());
    if (bits[0] === "throat") design.throat = bits[1];
    else if (bits[0] === "grip") design.grip = bits[1];
    else if (bits[0].includes("-")) {
      const [from, to] = bits[0].split("-").map(Number);
      design.sections.push({ from, to, color: bits[1], thin: bits[2] === "thin" });
    }
  }
  return design;
}

// A real-looking racket: grip, open throat, oval head with a frame, and a string bed.
// grip = bottom of the handle, throat = where the handle splits, center = middle of the head, top = tip.
function drawRacket(grip, throat, center, top, m, kit) {
  const frame = kit.racket_frame || "#222222";
  const accent = kit.racket_accent || "#888888";
  const strings = kit.strings || "#dddddd";
  const dx = top[0] - throat[0], dy = top[1] - throat[1];
  const longAxis = Math.hypot(top[0] - center[0], top[1] - center[1]);
  const across = 0.13 * m;
  const angle = Math.atan2(dy, dx);
  const a = Math.max(longAxis, across * 0.45);
  const b = across;

  const design = parseDesign(kit.racket_design);
  // handle with the grip wrap
  line(grip, throat, design.grip || kit.grip || "#ffffff", Math.max(2, 0.045 * m));
  // throat: two beams from the handle to the bottom of the head
  const cos = Math.cos(angle), sin = Math.sin(angle);
  const headBottom = [center[0] - cos * a, center[1] - sin * a];
  for (const sgn of [-1, 1]) {
    const side = [headBottom[0] - sin * b * 0.55 * sgn + cos * a * 0.15, headBottom[1] + cos * b * 0.55 * sgn + sin * a * 0.15];
    line(throat, side, design.throat || frame, Math.max(1.2, 0.025 * m));
  }

  ctx.save();
  ctx.translate(center[0], center[1]);
  ctx.rotate(angle);
  // strings, clipped to the inside of the head
  ctx.beginPath();
  ctx.ellipse(0, 0, a, b, 0, 0, Math.PI * 2);
  ctx.save();
  ctx.clip();
  ctx.fillStyle = "rgba(255,255,255,0.08)";
  ctx.fillRect(-a, -b, 2 * a, 2 * b);
  ctx.strokeStyle = strings;
  ctx.lineWidth = Math.max(0.5, 0.006 * m);
  const mains = 7, crosses = 9;
  ctx.beginPath();
  for (let i = 1; i < mains; i++) { const v = -b + (2 * b * i) / mains; ctx.moveTo(-a, v); ctx.lineTo(a, v); }
  for (let i = 1; i < crosses; i++) { const u = -a + (2 * a * i) / crosses; ctx.moveTo(u, -b); ctx.lineTo(u, b); }
  ctx.stroke();
  ctx.restore();
  // frame, with the accent color on the top half of the hoop
  ctx.lineWidth = Math.max(1.5, 0.028 * m);
  ctx.strokeStyle = frame;
  ctx.beginPath(); ctx.ellipse(0, 0, a, b, 0, 0, Math.PI * 2); ctx.stroke();
  if (design.sections.length) {
    for (const sec of design.sections) {
      ctx.strokeStyle = sec.color;
      ctx.lineWidth = sec.thin ? Math.max(0.6, 0.008 * m) : Math.max(1.5, 0.028 * m);
      ctx.beginPath(); ctx.ellipse(0, 0, a, b, 0, sec.from * 2 * Math.PI, sec.to * 2 * Math.PI); ctx.stroke();
    }
  } else {
    ctx.strokeStyle = accent;
    ctx.beginPath(); ctx.ellipse(0, 0, a, b, 0, -Math.PI * 0.35, Math.PI * 0.35); ctx.stroke();
  }
  ctx.restore();
}

function drawPlayer(role, t) {
  const [x, y] = playerAt(role, t);
  const m = metersToPixels(y);
  const playerIndex = role === "server" ? D.server_index : 1 - D.server_index;
  const kit = (D.kits && D.kits[role]) || {};
  const shirt = kit.shirt || PLAYER_COLORS[playerIndex];
  const shorts = kit.shorts || (playerIndex === 0 ? "#1f3b73" : "#2b2b2b");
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
  drawFeet(x, y, lift, m, kit, sliding);
  poly([P(x - 0.2, y, hip + 0.05), P(x + 0.2, y, hip + 0.05), P(x + 0.2, y, hip - 0.2), P(x - 0.2, y, hip - 0.2)], shorts);
  drawShirt(x, y, hip, shirt, kit);
  const head = P(x, y, hip + 0.76);
  ctx.beginPath();
  ctx.arc(head[0], head[1], 0.13 * m, 0, Math.PI * 2);
  ctx.fillStyle = "#e8c9a8";
  ctx.fill();
  drawHeadwear(head, m, kit);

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
  // Arm from the shoulder to the hand, then a full-length racket (about 0.69 m) in the same direction.
  const along = [tipX - shoulderX, tipY - y, tipZ - shoulderZ];
  const len = Math.hypot(...along) || 1;
  const dir = along.map(v => v / len);
  const hand3 = [shoulderX + dir[0] * 0.36, y + dir[1] * 0.36, shoulderZ + dir[2] * 0.36];
  const at = d => P(hand3[0] + dir[0] * d, hand3[1] + dir[1] * d, hand3[2] + dir[2] * d);
  const shoulder = P(shoulderX, y, shoulderZ);
  const hand = P(...hand3);
  line(shoulder, hand, "#e8c9a8", 0.09 * m);
  if (kit.wristband) {
    const wrist = P(hand3[0] - dir[0] * 0.05, hand3[1] - dir[1] * 0.05, hand3[2] - dir[2] * 0.05);
    line(wrist, hand, kit.wristband, 0.11 * m);
  }
  drawRacket(at(-0.08), at(0.2), at(0.45), at(0.61), m, kit);

  ctx.font = "600 14px -apple-system, Helvetica, Arial";
  ctx.textAlign = "center";
  ctx.fillStyle = "white";
  const label = SIDE[role] < 0 && !(VENUE.near_rows > 0) ? P(x, y, -0.6) : P(x, y, 2.15);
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
  } else if (D.venue && D.venue.frame) {
    // Scoreboard top left over the stands, shot card bottom right over the near crowd: neither covers the court.
    drawScoreboard(12, 10, 290, t);
    drawWinBar(12, 96, 290, t);
    if (t >= contactTimes[0] - 0.1 && t < phase.score) drawShotCard(shots[current], W - 322, H - 78, 310);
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
  drawFront();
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

def build_html(data, height=470):
    venue = data.get("venue") or {}
    data = {**data, "surface_color": venue.get("court", "#3A6EA5"), "surround_color": venue.get("surround", "#2C5687")}
    safe_json = json.dumps(data).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", safe_json).replace("__HEIGHT__", str(height))


def render_point(data, height=470):
    html = build_html(data, height)
    if hasattr(st, "iframe"):
        st.iframe(html, height="content")
    else:
        components.html(html, height=height + 60)
