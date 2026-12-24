#!/usr/bin/env node
// Paint the backdrops in art/ from the mockups' own drawing code.
//
//   node tools/make_art.mjs
//
// Colors are fitted to config.BRIGHTNESS, so run this again after changing it.
// The panel still works if you don't: the shading just gets a little coarser.
import fs from 'fs';
import path from 'path';
import vm from 'vm';
import {fileURLToPath} from 'url';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const read = name => fs.readFileSync(path.join(ROOT, name), 'utf8');
const BRIGHTNESS = +read('config.py').match(/^BRIGHTNESS = ([\d.]+)/m)[1];
const MOST_COLORS = 200;  // the rest of the 256 are for text and moving things
const LEVELS = 31;

const context = vm.createContext({Math, Date, Float32Array, Uint8Array});
vm.runInContext(read('docs/mockups/graphics/art.js') + `;
globalThis.art = {cache, scenes, draw, vista, fill, ramp, forest, cloud, mount, poly, tree, sunball, moon,
  px, rect, fbm, hash, step, mix, cl, stars, BAYER, H, W, PINK, reset() {fb.fill(0); sharp.fill(0)}, get fb() {return fb.slice()}, set fb(b) {fb.set(b)}}`, context);
const A = context.art;
const {px, fbm, mix, step, W, H} = A;

const painted = paint => {A.reset(); paint(); return A.fb};
const scene = (name, key, t = 0, now = new Date()) => {A.draw(A.scenes.find(s => s.n === name), t, now); return A.cache[key].slice()};
// Part of a picture, as [pixels, width, height]; see() says which pixels are there at all.
const save = (name, parts) => {
  const colors = [], count = new Map();
  for (const {fb, x0 = 0, w = W, y0 = 0, h = H, see = () => true} of parts)
    for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++) {
      if (!see(x, y)) {colors.push(null); continue}
      const dither = A.BAYER[(x & 3) + ((y & 3) << 2)];
      let color = 0;
      for (let k = 0; k < 3; k++) {
        let light = Math.pow(A.cl(fb[(y * W + x) * 3 + k] / 255), 2.2) * LEVELS * BRIGHTNESS;
        if (light < 1) light = Math.max(0, (light - .3) / .7);  // no lone specks in the dark
        const level = Math.floor(light + dither);
        color = color * 256 + Math.min(255, Math.round(level * 255 / LEVELS / BRIGHTNESS));
      }
      colors.push(color);
      if (color) count.set(color, (count.get(color) || 0) + 1);
    }
  const kept = [...count].sort((a, b) => b[1] - a[1]).slice(0, MOST_COLORS).map(e => e[0]);
  const apart = (a, b) => [16, 8, 0].reduce((sum, s) => sum + ((a >> s & 255) - (b >> s & 255)) ** 2, 0);
  const slot = new Map([[0, 0], [null, 255]]);
  for (const c of count.keys()) {
    let at = kept.indexOf(c);
    if (at < 0) at = kept.reduce((best, k, i) => apart(c, k) < apart(c, kept[best]) ? i : best, 0);
    slot.set(c, at + 1);
  }
  fs.writeFileSync(path.join(ROOT, 'art', name + '.bin'), Buffer.concat([
    Buffer.from([kept.length, ...kept.flatMap(c => [c >> 16, c >> 8 & 255, c & 255])]),
    Buffer.from(colors.map(c => slot.get(c)))]));
  console.log(name, colors.length, 'pixels', count.size, 'colors');
};

for (const key of ['ashland', 'shasta', 'bachelor', 'diamond'])
  save('snow_' + key, [{fb: painted(() => A.vista(key))}]);
const road = scene('Road to the mountain', 'road');
for (let i = 0; i < W * 31 * 3; i++) road[i] *= .3;  // the words go here
save('road', [{fb: road}]);
save('powder', [{fb: scene('Powder alert', 'pow')}]);

const night = (low = 0x24407e) => A.fill((x, y) => A.ramp([[0, 0x02040c], [.6, 0x0b1840], [1, low]], y / H));
save('stakes', [{fb: painted(() => {night(); A.forest(62, 40, 8, 20, 3, {c: 0x0a1730, rim: 0x15294a})})}]);

// The range as it is above the freezing level, then as it is below.
const range = snowy => () => {
  A.fill((x, y) => A.ramp([[0, 0x03050f], [.5, 0x142552], [1, 0x4e6aa8]], y / 50));
  const ridge = A.poly([[-2, 48], [8, 37], [16, 31], [23, 37], [32, 45], [40, 34], [47, 17], [51, 15], [58, 28], [64, 42], [72, 34],
    [80, 22], [84, 21], [92, 33], [98, 41], [106, 33], [112, 18], [114, 17], [118, 29], [128, 42], [130, 43]]);
  for (const [peak, x0, x1] of [[16, 0, 33], [50, 32, 65], [82, 64, 99], [113, 98, 128]]) A.mount(ridge, peak, {x0, x1, seed: peak, snow: 90});
  if (!snowy) for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) if (y >= ridge(x) - 1)
    px(x, y, mix(mix(0x4a6844, 0x1f3428, fbm(x * .25, y * .25) * 1.3), 0x0b1614, (y - ridge(x)) / 40));
  A.forest(66, 30, 6, 13, 12, snowy ? {c: 0x0a1626, rim: 0x24405c, snow: .4} : {c: 0x07130f, rim: 0x1d3a2a});
};
save('range', [{fb: painted(range(true))}, {fb: painted(range(false))}]);

// One day's column for each kind of weather, 26 wide, in the order five_day.py lists them.
const DAY = 26;
const sky = kind => {
  const gray = [[0, 0x03050c], [.5, 0x121c34], [1, 0x33456e]], blue = [[0, 0x03060f], [.5, 0x0f2f60], [1, 0x4a7ab8]];
  A.fill((x, y) => A.ramp(kind === 'clear' || kind === 'partly' ? blue : gray, y / H));
  if (kind === 'clear') A.sunball(12.5, 20, 5);
  if (kind === 'partly') {A.sunball(16, 17, 4.5); A.cloud(10, 23, 9, 4, {seed: 4, lit: 0xffffff, dark: 0x7f97bd})}
  if (kind === 'cloudy') {A.cloud(12.5, 20, 12, 7, {seed: 3, lit: 0xdfe6f6, dark: 0x4a5878})}
  if (kind === 'fog') for (let y = 13; y < 28; y++) for (let x = 0; x < DAY; x++) px(x, y, 0xa8b0b4, step(.35, .7, fbm(x * .09, y * .45)) * .8);
  if (['snow', 'rain', 'thunder'].includes(kind)) A.cloud(12.5, 20, 12, 7, {seed: 2, lit: kind === 'snow' ? 0xb7c2da : 0x8a97b0, dark: 0x2d3954});
  if (kind === 'thunder') for (const [x, y] of [[14, 21], [13, 22], [13, 23], [12, 24], [14, 24], [13, 24], [13, 25], [12, 26], [12, 27], [11, 28]]) px(x, y, 0xffd84a);
};
save('days', ['clear', 'partly', 'cloudy', 'fog', 'snow', 'rain', 'thunder', 'none'].map(kind => ({fb: painted(() => sky(kind)), w: DAY})));

// A snowbank with its trees, 42 wide and 60 tall, the snow starting at row 16; and the night behind it.
const top = x => 17 + (fbm(x * .12, 1) - .5) * 5, seen = new Set();
const bank = painted(() => {
  for (let x = 0; x < 42; x++) for (let y = Math.floor(top(x)); y < 60; y++) {
    const d = y - top(x), band = Math.sin(d * .95 + fbm(x * .08, 6) * 5);
    px(x, y, mix(mix(0xffffff, 0x4a74c4, d / 17), 0x274a94, band > .72 && d > 3 ? .45 : 0));
  }
  A.tree(35, 17, 15, 0x0c1c26, .45, 0x24474a);
  A.tree(29, 18, 9, 0x0c1c26, .45, 0x24474a);
});
for (let p = 0; p < W * H; p++) if (bank[p * 3] + bank[p * 3 + 1] + bank[p * 3 + 2] > 0) seen.add(p);
save('bank', [{fb: painted(() => night(0x1f3f78))}, {fb: bank, w: 42, h: 60, see: (x, y) => seen.has(y * W + x)}]);

// The other screens. tint() leans a picture toward a color; over() paints more on it.
const tint = (fb, color, k) => fb.map((v, i) => v * (1 - k) + (color >> 16 - i % 3 * 8 & 255) * k);
const over = (fb, paint) => {A.reset(); A.fb = fb; paint(); return A.fb};
const NIGHT = 0x22345f;

const valley = Object.fromEntries(['rain', 'clear', 'snow', 'night', 'fog'].map((kind, i) => [kind, scene('Right now', 'now' + 'rswnf'[i], i * 4)]));
const puffs = (lit, dark) => () => {A.cloud(84, 20, 16, 6, {seed: 7, lit, dark}); A.cloud(108, 10, 17, 6, {seed: 3, lit, dark}); A.cloud(66, 9, 13, 4, {seed: 5, lit, dark})};
for (const [kind, fb] of [['rain', valley.rain], ['snow', valley.snow], ['fog', valley.fog],
  ['cloudy', tint(valley.rain, 0x93a4b8, .16)], ['thunder', tint(valley.rain, 0x1c2040, .3)]]) {
  save('now_' + kind, [{fb}]);
  save('now_' + kind + '_night', [{fb: tint(fb, NIGHT, .6)}]);
}
save('now_clear', [{fb: valley.clear}]);
save('now_clear_night', [{fb: valley.night}]);
save('now_partly', [{fb: over(valley.clear, puffs(0xffffff, 0x8fb0d0))}]);
save('now_partly_night', [{fb: over(valley.night, puffs(0x46557c, 0x141c34))}]);

for (const [name, key, hour] of [['night', 'n', 0], ['morning', 'm', 8], ['day', 'd', 12], ['evening', 'e', 17]])
  save('clock_' + name, [{fb: scene('Clock', 'clock' + key, 0, new Date(2026, 0, 1, hour))}]);

// The sky through one day, midnight to midnight, with the sun up from 7.5 to 16.9.
save('day', [{fb: painted(() => {
  A.fill((x, y) => {
    const h = x / 128 * 24, v = y / 50, day = step(7.1, 9, h) * (1 - step(15.2, 17, h));
    const dusk = Math.exp(-(((h - 16.9) / .9) ** 2)) + Math.exp(-(((h - 7.5) / .9) ** 2));
    const c = mix(A.ramp([[0, 0x02040f], [1, 0x101f4c]], v), A.ramp([[0, 0x0a2c5c], [1, 0x6fb1e0]], v), day);
    return mix(c, A.ramp([[0, 0x2c1a4e], [.5, 0xa83f5e], [1, 0xffa048]], v), A.cl(dusk) * .85);
  });
  for (let i = 0; i < 70; i++) {
    const x = (A.hash(i, 2) * 64 + 98) % 128;
    px(x, A.hash(i, 3) * 38, 0xdfe6ff, .3 + A.hash(i, 4) * .6);
  }
})}]);

save('river', [{fb: scene('River right now', 'riv')}]);

const air = [0, 4, 8].map(t => scene('Air quality', 'air' + [42, 104, 187][t / 4], t));
save('air_0', [{fb: air[0]}]);
save('air_1', [{fb: air[0].map((v, i) => v * .6 + air[1][i] * .4)}]);
save('air_2', [{fb: air[1]}]);
save('air_3', [{fb: air[2]}]);

save('sun_moon', [{fb: scene('Sun and moon', 'sm')}]);
save('night_sky', [{fb: scene('Night sky', 'ns')}]);
save('sky_event', [{fb: scene('Next sky event', 'ev')}]);

// The map, with the river on it and then the river's course as (column, row) pairs.
const course = vm.runInContext(`(() => {${read('docs/mockups/graphics/art.js').match(/const LL=[\s\S]*?(?=\n    paint\('map')/)[0]}; return pts})()`, context);
scene('Down the Rogue', 'map');
save('map', [{fb: over(A.cache.map, () => course.forEach(([x, y], i) => {
  px(x, y, 0x4fb4ff); px(x, y + 1, 0x2a7fd8);
  if (i / course.length > .72) px(x + 1, y, 0x4fb4ff);
}))}]);
fs.appendFileSync(path.join(ROOT, 'art', 'map.bin'), Buffer.from(course.flatMap(([x, y]) => [Math.floor(x), Math.floor(y)])));
