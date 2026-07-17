// Generates a KoreNation Sovereign app icon (256x256 PNG) — deep-navy field with a
// sovereign-gold ring + diamond emblem. Self-contained (Node zlib, no image deps).
import zlib from 'node:zlib';
import fs from 'node:fs';

const S = 256;
const cx = S / 2;
const cy = S / 2;

// KoreNation palette
const NAVY_EDGE = [10, 22, 40]; // #0a1628
const NAVY_CTR = [26, 39, 68]; // #1a2744
const GOLD = [200, 168, 78]; // #c8a84e
const GOLD_HI = [226, 205, 134]; // #e2cd86

function lerp(a, b, t) {
  return [
    Math.round(a[0] + (b[0] - a[0]) * t),
    Math.round(a[1] + (b[1] - a[1]) * t),
    Math.round(a[2] + (b[2] - a[2]) * t),
  ];
}

const raw = Buffer.alloc(S * (S * 4 + 1)); // rows prefixed with filter byte
let o = 0;
for (let y = 0; y < S; y++) {
  raw[o++] = 0; // filter: none
  for (let x = 0; x < S; x++) {
    const dx = x - cx;
    const dy = y - cy;
    const r = Math.hypot(dx, dy) / (S / 2); // 0 at center, 1 at edge
    // radial navy gradient background
    let [rr, gg, bb] = lerp(NAVY_CTR, NAVY_EDGE, Math.min(1, r));
    let a = 255;

    // outer gold ring (annulus)
    if (r > 0.74 && r < 0.82) [rr, gg, bb] = GOLD;
    // thin inner gold ring
    else if (r > 0.62 && r < 0.645) [rr, gg, bb] = GOLD_HI;

    // central gold diamond (rotated square): |dx|+|dy| <= half-diagonal
    const dsum = (Math.abs(dx) + Math.abs(dy)) / (S / 2);
    if (dsum < 0.34) {
      [rr, gg, bb] = dsum < 0.30 ? GOLD : GOLD_HI; // gold fill + brighter edge
    } else if (dsum < 0.40) {
      // navy gap between diamond and rings — leave background
    }

    // round the corners (transparent outside the disc)
    if (r > 0.98) a = 0;

    raw[o++] = rr;
    raw[o++] = gg;
    raw[o++] = bb;
    raw[o++] = a;
  }
}

function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const t = Buffer.from(type, 'ascii');
  const body = Buffer.concat([t, data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body) >>> 0, 0);
  return Buffer.concat([len, body, crc]);
}

function crc32(buf) {
  let c = ~0;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
  }
  return ~c;
}

const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
const ihdr = Buffer.alloc(13);
ihdr.writeUInt32BE(S, 0);
ihdr.writeUInt32BE(S, 4);
ihdr[8] = 8; // bit depth
ihdr[9] = 6; // color type RGBA
const idat = zlib.deflateSync(raw, { level: 9 });
const png = Buffer.concat([
  sig,
  chunk('IHDR', ihdr),
  chunk('IDAT', idat),
  chunk('IEND', Buffer.alloc(0)),
]);

fs.mkdirSync('build', { recursive: true });
fs.writeFileSync('build/icon.png', png);
console.log('wrote build/icon.png', png.length, 'bytes (256x256 KoreNation sovereign emblem)');
