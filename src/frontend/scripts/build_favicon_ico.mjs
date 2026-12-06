// Renders public/favicon.ico (16, 32 and 48 px) and public/apple-touch-icon.png (180 px) from
// public/mark.png, the brand mark, for clients that only ask for those. Run after changing the
// mark: npm run favicon-ico
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const mark = fs.readFileSync(path.join(rootDir, "public", "mark.png")).toString("base64");
const outFile = path.join(rootDir, "public", "favicon.ico");
const sizes = [16, 32, 48];

const browser = await chromium.launch();
const images = [];
for (const size of sizes) {
  const page = await browser.newPage({ viewport: { width: size, height: size } });
  await page.setContent(
    `<!doctype html><style>html,body{margin:0}img{display:block}</style>` +
      `<img src="data:image/png;base64,${mark}" width="${size}" height="${size}">`
  );
  images.push(await page.locator("img").screenshot({ omitBackground: true }));
  await page.close();
}

// iOS rounds the corners itself and shows transparency black: the tile's blue fills the corners
const touch = await browser.newPage({ viewport: { width: 180, height: 180 } });
await touch.setContent(
  `<!doctype html><style>html,body{margin:0;background:#2E3F78}img{display:block}</style>` +
    `<img src="data:image/png;base64,${mark}" width="180" height="180">`
);
await touch
  .locator("img")
  .screenshot({ path: path.join(rootDir, "public", "apple-touch-icon.png") });
await touch.close();
await browser.close();

// ICO container with PNG entries: 6-byte header, a 16-byte entry per image, then the images
const header = Buffer.alloc(6);
header.writeUInt16LE(0, 0);
header.writeUInt16LE(1, 2);
header.writeUInt16LE(images.length, 4);
let offset = header.length + 16 * images.length;
const entries = images.map((png, i) => {
  const entry = Buffer.alloc(16);
  entry.writeUInt8(sizes[i], 0);
  entry.writeUInt8(sizes[i], 1);
  entry.writeUInt16LE(1, 4);
  entry.writeUInt16LE(32, 6);
  entry.writeUInt32LE(png.length, 8);
  entry.writeUInt32LE(offset, 12);
  offset += png.length;
  return entry;
});
fs.writeFileSync(outFile, Buffer.concat([header, ...entries, ...images]));
console.log(`Wrote ${path.relative(rootDir, outFile)}`);
