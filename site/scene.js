/** The dotted pictures on the site, and the movement that follows the scroll. Everything is drawn here; there are no image files. */

/** Size of one dot in CSS pixels. Big screens get bigger dots, so there is not more to draw. */
const dot = () => (innerWidth > 1500 ? 4 : 3);
// Ordered dithering: a dot is lit where the picture is brighter than this repeating pattern.
const BAYER = [0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36, 14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22, 3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21].map((x) => (x + 0.5) / 64);
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const clamp = (x) => Math.min(1, Math.max(0, x));

const colour = (r, g, b) => (255 << 24) | (b << 16) | (g << 8) | r; // the byte order of canvas pixels

/** Asks light(x, y, limit) for the colour of each dot, or 0 for none. A dot is lit when its brightness is over the limit. */
function dither(canvas, prepare, from = 0, to = Infinity) {
  const w = Math.ceil(canvas.clientWidth / dot());
  const h = Math.ceil(canvas.clientHeight / dot());
  if (!w || !h) return;
  if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
  const first = Math.max(0, Math.floor(from / dot()));
  const last = Math.min(h, Math.ceil(to / dot()));
  if (last <= first) return;
  const pen = canvas.getContext("2d");
  const image = pen.createImageData(w, last - first);
  const out = new Int32Array(image.data.buffer);
  const light = prepare(w, h);
  for (let y = first, i = 0; y < last; y++) {
    const pattern = (y & 7) * 8;
    for (let x = 0; x < w; x++) out[i++] = light(x, y, BAYER[pattern + (x & 7)]);
  }
  pen.putImageData(image, 0, first);
}

function glow(canvas) {
  const shade = colour(...getComputedStyle(canvas).color.match(/\d+/g).slice(0, 3).map(Number));
  dither(canvas, (w, h) => {
    const wide = Math.max(w * 0.5, 110);
    return (x, y, limit) => ((1 - Math.hypot((x - w / 2) / wide, (y - h * 0.62) / (h * 0.5))) * 0.95 > limit ? shade : 0);
  });
}

/** The same two whole numbers always give the same number from 0 to 1. */
function noise(a, b) {
  let n = Math.imul(a, 374761393) + Math.imul(b, 668265263);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}
const PAPER = colour(244, 241, 232);
const PEN = colour(255, 214, 64);
const AIR = colour(255, 196, 40);

/** A planet made of paper: lines of text run over the horizon, and some words are highlighted. */
function planet(canvas, moved) {
  const horizon = (innerHeight * 0.74) / dot();
  dither(canvas, (w, h) => {
    const wide = Math.max(w, 260);
    return (x, y, limit) => {
      const middle = x - w / 2;
      const side = middle / wide;
      const below = y - horizon - side * side * 0.25 * wide;
      if (below < 0) {
        const air = 1 + below / 24;
        return air > 0 && air * air * 0.8 > limit ? AIR : 0;
      }
      const fade = 1.1 - (y - horizon) / (h - horizon);
      if (below > 12 && side < 0.44 && side > -0.44) {
        const near = Math.sqrt(below + 1); // lines get taller towards the reader
        const row = near * 1.15 - moved / 90;
        const line = Math.floor(row);
        const part = row - line;
        if (part > 0.2 && part < 0.8) {
          const across = middle / (near * 4.4) + noise(line, 3) * 9;
          const word = Math.floor(across);
          const ink = part > 0.36 && part < 0.64 && across - word < 0.55 + 0.35 * noise(line, word) && noise(line, 9) > 0.1;
          if (noise(line * 3 + 1, Math.floor(word / 3)) > 0.88) return !ink && fade * 1.1 > limit ? PEN : 0;
          if (ink) return fade * 0.95 * (1 - (below - 12) / 30) > limit ? PAPER : 0;
        }
      }
      return fade * 0.95 > limit ? PAPER : 0;
    };
  }, moved, moved + innerHeight + 80);
}

export function setUpScenes() {
  const sky = document.querySelector("#sky");
  const scenes = [...document.querySelectorAll(".scene")];
  const marks = [...document.querySelectorAll(".index a")];
  const nav = document.querySelector("nav");
  let waiting = false;
  const draw = () => {
    waiting = false;
    nav.classList.toggle("down", scrollY > innerHeight * 0.35);
    if (!sky.clientWidth) return; // another page is open
    if (scrollY < sky.clientHeight) planet(sky, scrollY);
    let current = -1;
    scenes.forEach((scene, i) => {
      const { top, height } = scene.getBoundingClientRect();
      if (top < innerHeight * 0.5 && top + height > innerHeight * 0.5) current = i;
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
  const sizes = new ResizeObserver((all) => all.forEach(({ target }) => (target === sky ? ask() : glow(target))));
  for (const canvas of document.querySelectorAll("canvas")) sizes.observe(canvas);
  // These links move within the homepage, so they must not change the address that chooses the page.
  marks.forEach((a, i) => a.addEventListener("click", (event) => {
    event.preventDefault();
    scrollTo({ top: scenes[i].getBoundingClientRect().top + scrollY + innerHeight * 0.02, behavior: calm.matches ? "auto" : "smooth" });
  }));
  draw();
}
