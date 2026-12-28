/** The space pictures on the site, and the movement that follows the scroll. Everything is drawn here; there are no image files. */

/** Size of one dot in CSS pixels. Big screens get bigger dots, so there is not more to draw. */
const dot = () => (innerWidth > 1500 ? 4 : 3);
// Ordered dithering: a dot is lit where the picture is brighter than this repeating pattern.
const BAYER = [0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36, 14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22, 3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21].map((x) => (x + 0.5) / 64);
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const clamp = (x) => Math.min(1, Math.max(0, x));

const colour = (r, g, b) => (255 << 24) | (b << 16) | (g << 8) | r; // the byte order of canvas pixels

/** Asks light(x, y, limit) for the colour of each dot, or 0 for none. A dot is lit when its brightness is over the limit. */
function dither(canvas, prepare) {
  const w = Math.ceil(canvas.clientWidth / dot());
  const h = Math.ceil(canvas.clientHeight / dot());
  if (!w || !h) return;
  if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
  const pen = canvas.getContext("2d");
  const image = pen.createImageData(w, h);
  const out = new Int32Array(image.data.buffer);
  const light = prepare(w, h);
  for (let y = 0, i = 0; y < h; y++) {
    const pattern = (y & 7) * 8;
    for (let x = 0; x < w; x++) out[i++] = light(x, y, BAYER[pattern + (x & 7)]);
  }
  pen.putImageData(image, 0, 0);
}

/** The same two whole numbers always give the same number from 0 to 1. */
function noise(a, b) {
  let n = Math.imul(a, 374761393) + Math.imul(b, 668265263);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

// Maps of made-up worlds: one height from 0 to 1 for each place. They wrap around from right to left.
const WIDE = 512;
const HIGH = 256;
const maps = new Map();
/** Rough heights, or long soft bands like those of a gas planet when across is small. */
function world(seed, across = 8, down = 4) {
  const key = [seed, across, down].join();
  if (maps.has(key)) return maps.get(key);
  const map = new Float32Array(WIDE * HIGH);
  const ease = (x) => x * x * (3 - 2 * x);
  for (let octave = 0, size = 0.5; octave < 5; octave++, size /= 2) {
    const columns = across << octave;
    const rows = down << octave;
    for (let y = 0, i = 0; y < HIGH; y++) {
      const v = (y / HIGH) * rows;
      const row = Math.floor(v);
      const fy = ease(v - row);
      for (let x = 0; x < WIDE; x++, i++) {
        const u = (x / WIDE) * columns;
        const column = Math.floor(u);
        const fx = ease(u - column);
        const next = (column + 1) % columns;
        const at = (c, r) => noise(c + seed * 1000 + octave * 100000, r);
        const top = at(column, row) * (1 - fx) + at(next, row) * fx;
        const low = at(column, row + 1) * (1 - fx) + at(next, row + 1) * fx;
        map[i] += (top * (1 - fy) + low * fy) * size;
      }
    }
  }
  maps.set(key, map);
  return map;
}
/** The height at a place: u goes once around the world from 0 to 1, v from pole to pole. */
const height = (map, u, v) => map[(Math.floor(v * HIGH) & (HIGH - 1)) * WIDE + (Math.floor(u * WIDE) & (WIDE - 1))];

const paints = (...list) => list.map((hex) => colour(...hex.match(/../g).map((x) => parseInt(x, 16))));
/** Mixes the two nearest paints with dots, so a few colours look like many. */
const mix = (list, tone, limit) => list[Math.floor(clamp(tone) * (list.length - 1) * 0.999 + limit)];

// From the night side to the sunlit side. They stay dim enough for white text on top.
const WORLDS = {
  saturn: { map: [3, 2, 14], paint: paints("0d0802", "3a2407", "6e470c", "9a6a16", "c08e2c"), ring: paints("1c1204", "5c3f10", "94691f", "c79a45") },
  mars: { map: [11, 8, 4], paint: paints("0f0304", "3d0d10", "74201c", "a63c28", "c9603a"), rough: 1.5, cap: true },
  neptune: { map: [5, 3, 9], paint: paints("08051a", "231554", "432c8c", "6749b9", "8d70dc"), moon: true },
  ocean: { map: [23, 6, 3], paint: paints("020a18", "0a2650", "124785", "1f69b8", "4b93d8"), land: paints("03100f", "0d3536", "1c5a52", "33806b", "5fa587") },
  moss: { map: [31, 7, 4], paint: paints("020d09", "0a2f22", "14543c", "22795a", "48a580"), rough: 1.3, moon: true },
};

/** Draws the planet named in the canvas's data-planet. It turns as spin grows; spin 1 is once around. */
function planet(canvas, spin = 0) {
  const { map: [seed, across, down], paint, ring, rough = 0.8, cap, moon, land } = WORLDS[canvas.dataset.planet];
  const map = world(seed, across, down);
  const small = canvas.closest(".stage");
  dither(canvas, (w, h) => {
    const r = small ? Math.min(h * 0.34, w * 0.42) : Math.min(h * 0.56, w * 0.46);
    const cx = w / 2;
    const cy = r + h * (small ? 0.09 : 0.13);
    const [mx, my, mr] = [cx + r * 1.45, cy - r * 0.62, r * 0.13];
    const ball = (x, y) => Math.max(0, x * -0.52 + y * -0.6 + Math.sqrt(Math.max(0, 1 - x * x - y * y)) * 0.61);
    return (px, py, limit) => {
      const x = (px - cx) / r;
      const y = (py - cy) / r;
      const far = x * x + y * y;
      if (ring) {
        const along = x * 0.94 - y * 0.34;
        const over = x * 0.34 + y * 0.94;
        const out = Math.hypot(along, over / 0.24);
        if (out > 1.3 && out < 2.15 && (over > 0 || far > 1) && Math.abs(out - 1.83) > 0.035) {
          return mix(ring, 0.35 + 0.5 * noise(Math.floor(out * 26), 7) - (along > 0 ? 0.12 : small ? 0.4 : 0), limit);
        }
      }
      if (far < 1) {
        const z = Math.sqrt(1 - far);
        // The poles lean a little, so the bands are not level.
        const lean = y * 0.95 + x * 0.3;
        const u = Math.atan2(x * 0.95 - y * 0.3, z) / (2 * Math.PI) + spin + 1;
        const v = Math.asin(lean) / Math.PI + 0.5;
        const ground = height(map, u, v);
        const light = ball(x, y);
        if (cap && lean < -0.86 + ground * 0.12) return mix(paint, light + 0.35, limit);
        if (land && ground > 0.53) return mix(land, light * (0.6 + ground * 0.7), limit);
        return mix(paint, light * (1 + (ground - 0.5) * rough * 2), limit);
      }
      if (moon) {
        const a = (px - mx) / mr;
        const b = (py - my) / mr;
        if (a * a + b * b < 1) return mix(paint, ball(a, b) * 1.1, limit);
      }
      return 0;
    };
  });
}

const AIR = paints("06122b", "123a78", "2f7bd0", "8cc6ff", "f2f9ff");
const SUN = paints("5a2c06", "c06d10", "ffc23c", "fff3c4");
const NIGHT = paints("02040a", "071226", "0d2244", "17386a");
const CITY = colour(255, 208, 92);

/** The view from orbit: a planet at night with its cities lit, and the sun coming up behind it. */
function orbit(canvas) {
  const horizon = (innerHeight * 0.72) / dot();
  const map = world(23, 8, 4);
  dither(canvas, (w, h) => {
    const r = Math.max(w * 0.95, 300);
    const cx = w / 2;
    const cy = horizon + r;
    const sx = cx + Math.min(w * 0.3, 190);
    const sy = cy - Math.sqrt(r * r - (sx - cx) ** 2);
    const flare = Math.min(75, w * 0.3);
    return (px, py, limit) => {
      const x = (px - cx) / r;
      const y = (py - cy) / r;
      const from = Math.sqrt(x * x + y * y);
      const over = (from - 1) * r;
      const near = 1 - Math.hypot(px - sx, (py - sy) * 1.25) / flare;
      if (over >= 0) {
        const sun = near > 0 ? near * near * 1.7 : 0;
        if (sun > limit) return mix(SUN, sun, limit);
        const air = 1 - over / 20;
        return air > 0 && air * air > limit ? mix(AIR, air * 0.55 + Math.max(0, near) * 0.5, limit) : 0;
      }
      const fade = (h - py) / (h - horizon) * 1.7;
      if (fade < limit) return 0;
      const dawn = Math.exp(over / 7);
      if (dawn > 0.12) return mix(AIR, dawn * (0.62 + Math.max(0, near) * 0.6), limit);
      const u = (Math.atan2(x, Math.sqrt(1 - Math.min(1, from * from))) / (2 * Math.PI)) * 2 + 1;
      const v = (Math.asin(y) / Math.PI) * 2 + 2; // from 1 to 2, so the edge of the map never shows
      const ground = height(map, u, v);
      const town = height(map, u * 3, v * 3);
      if (ground > 0.52 && town > 0.55 && noise(Math.floor(u * WIDE * 2), Math.floor(v * HIGH * 2)) < (town - 0.52) * 2.4) return CITY;
      return mix(NIGHT, (ground > 0.52 ? 0.45 : 0.12) + (ground - 0.5) * 0.9 + Math.exp(over / 40) * 0.4, limit);
    };
  });
}

/** The stars behind every page. */
function stars(canvas) {
  const w = (canvas.width = Math.ceil(canvas.clientWidth / 2));
  const h = (canvas.height = Math.ceil(canvas.clientHeight / 2));
  const pen = canvas.getContext("2d");
  const shades = ["#ffffff", "#ffffff", "#a9c8ff", "#ffe0a3", "#d3c2ff"];
  for (let i = 0; i < (w * h) / 1000; i++) {
    const x = Math.floor(noise(i, 1) * w);
    const y = Math.floor(noise(i, 2) * h);
    const bright = noise(i, 3) ** 3;
    if (Math.abs(x / w - 0.5) < 0.33 && i % 3) continue; // fewer stars behind the text
    pen.fillStyle = shades[i % shades.length];
    pen.globalAlpha = 0.22 + bright * 0.7;
    pen.fillRect(x, y, 1, 1);
    if (bright > 0.86) {
      pen.globalAlpha = 0.35;
      pen.fillRect(x - 1, y, 3, 1);
      pen.fillRect(x, y - 1, 1, 3);
    }
  }
}

export function setUpScenes() {
  const sky = document.querySelector("#sky");
  const space = document.querySelector("#stars");
  const scenes = [...document.querySelectorAll(".scene")];
  const marks = [...document.querySelectorAll(".index a")];
  const nav = document.querySelector("nav");
  let waiting = false;
  const draw = () => {
    waiting = false;
    nav.classList.toggle("down", scrollY > innerHeight * 0.35);
    // The stars are far away, so they move less than the page.
    space.style.transform = `translateY(${calm.matches ? 0 : -Math.min(scrollY * 0.05, innerHeight * 0.5)}px)`;
    if (!sky.clientWidth) return; // another page is open
    let current = -1;
    scenes.forEach((scene, i) => {
      const { top, height } = scene.getBoundingClientRect();
      if (top < innerHeight * 0.5 && top + height > innerHeight * 0.5) current = i;
      if (top < innerHeight && top + height > 0) planet(scene.querySelector("canvas"), calm.matches ? 0 : -top / innerHeight / 9);
      scene.style.setProperty("--p", calm.matches ? 1 : clamp(1 - (top + innerHeight * 0.05) / (innerHeight * 0.8)));
    });
    marks.forEach((a, i) => a.classList.toggle("on", i === current));
  };
  const ask = () => {
    if (!waiting) requestAnimationFrame(draw);
    waiting = true;
  };
  addEventListener("scroll", ask, { passive: true });
  addEventListener("resize", ask);
  addEventListener("hashchange", ask);
  calm.addEventListener("change", ask);
  const sizes = new ResizeObserver((all) => all.forEach(({ target }) => {
    if (target === space) stars(space);
    else if (target === sky) orbit(sky);
    else if (target.closest(".scene")) ask();
    else planet(target);
  }));
  for (const canvas of document.querySelectorAll("canvas")) sizes.observe(canvas);
  // These links move within the homepage, so they must not change the address that chooses the page.
  marks.forEach((a, i) => a.addEventListener("click", (event) => {
    event.preventDefault();
    scrollTo({ top: scenes[i].getBoundingClientRect().top + scrollY + innerHeight * 0.02, behavior: calm.matches ? "auto" : "smooth" });
  }));
  draw();
}
