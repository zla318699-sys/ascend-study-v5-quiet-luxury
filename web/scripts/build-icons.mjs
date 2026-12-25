// Draws the app icons from one SVG with the browser that the end-to-end tests already use.
import { chromium } from "@playwright/test";
import { readFile } from "node:fs/promises";

const here = new URL("../public/", import.meta.url);
const icon = await readFile(new URL("icons/icon.svg", here), "utf8");
const full = await readFile(new URL("icons/icon-maskable.svg", here), "utf8");
const targets = [
  ["icon-192", 192, icon],
  ["icon-512", 512, icon],
  ["maskable-512", 512, full],
  ["apple-touch-icon", 180, full],
];

const browser = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
for (const [name, size, svg] of targets) {
  const page = await browser.newPage({ viewport: { width: size, height: size } });
  await page.setContent(`<style>*{margin:0}svg{display:block;width:${size}px;height:${size}px}</style>${svg}`);
  await page.screenshot({ path: new URL(`icons/${name}.png`, here).pathname, omitBackground: true });
  await page.close();
}
await browser.close();
console.log(`${targets.length} icons written`);
