import sharp from 'sharp';
import { mkdir, writeFile, readdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const size = 512;
const pixels = Buffer.alloc(size * size * 4);
for (let row = 0; row < size; row++) {
  for (let column = 0; column < size; column++) {
    const offset = (row * size + column) * 4;
    const vertical = column >= 146 && column <= 187 && row >= 120 && row <= 392;
    const diagonal = row >= 120 && row <= 392 && column >= 180 && column <= 370 &&
      Math.abs(column - (205 + Math.abs(row - 256) * 0.98)) < 26;
    const accent = column >= 330 && column <= 386 && row >= 353 && row <= 395;
    // OMEGA_FULL crest: transparent field — the monogram floats on whatever
    // surface renders it (topbar, splash, launcher) instead of a filled tile.
    const color = vertical || diagonal ? [22, 99, 79, 255] : accent ? [211, 176, 85, 255] : [22, 99, 79, 0];
    pixels[offset] = color[0]; pixels[offset + 1] = color[1]; pixels[offset + 2] = color[2]; pixels[offset + 3] = color[3];
  }
}
await mkdir(resolve(root, 'public'), { recursive: true });
for (const dimension of [192, 512]) {
  const image = await sharp(pixels, { raw: { width: size, height: size, channels: 4 } }).resize(dimension, dimension).png().toBuffer();
  await writeFile(resolve(root, `public/icon-${dimension}.png`), image);
}
const resources = resolve(root, 'android/app/src/main/res');
if (existsSync(resources)) {
  for (const [density, dimension] of Object.entries({ mdpi: 48, hdpi: 72, xhdpi: 96, xxhdpi: 144, xxxhdpi: 192 })) {
    const folder = resolve(resources, `mipmap-${density}`);
    await mkdir(folder, { recursive: true });
    for (const name of ['ic_launcher', 'ic_launcher_round', 'ic_launcher_foreground']) {
      const targetSize = name === 'ic_launcher_foreground' ? dimension * 2 : dimension;
      await sharp(pixels, { raw: { width: size, height: size, channels: 4 } }).resize(targetSize, targetSize)
        .png().toFile(resolve(folder, `${name}.png`));
    }
  }
  for (const entry of await readdir(resources, { withFileTypes: true })) {
    if (!entry.isDirectory() || !entry.name.startsWith('drawable')) continue;
    const splash = resolve(resources, entry.name, 'splash.png');
    if (existsSync(splash)) {
      const logo = await sharp(pixels, { raw: { width: size, height: size, channels: 4 } }).resize(160, 160).png().toBuffer();
      await sharp({ create: { width: 640, height: 640, channels: 4, background: '#f4f6f5' } })
        .composite([{ input: logo, gravity: 'center' }]).png().toFile(splash);
    }
  }
}
process.stdout.write('Generated KoreKYC bitmap app icons and available Android resources.\n');