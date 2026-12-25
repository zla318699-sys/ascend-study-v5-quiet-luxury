// OKLCH maths and WCAG contrast. No dependencies: the tokens must be reproducible from this folder alone.
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const gam = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);

export const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
export const hex = (c) => "#" + c.map((x) => Math.round(clamp(x) * 255).toString(16).padStart(2, "0")).join("").toUpperCase();

export function oklab(value) {
  const [r, g, b] = rgb(value).map(lin);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

export function oklch(value) {
  const [L, a, b] = oklab(value);
  return [L, Math.hypot(a, b), (Math.atan2(b, a) * 180) / Math.PI];
}

function toRgb([L, C, H]) {
  const a = C * Math.cos((H * Math.PI) / 180);
  const b = C * Math.sin((H * Math.PI) / 180);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

/** Keeps lightness and hue, and lowers chroma until the colour exists in sRGB. */
export function from([L, C, H]) {
  let chroma = C;
  while (chroma > 0 && toRgb([L, chroma, H]).some((x) => x < -0.0005 || x > 1.0005)) chroma -= 0.002;
  return hex(toRgb([L, Math.max(chroma, 0), H]).map((x) => gam(clamp(x))));
}

export const luminance = (value) => {
  const [r, g, b] = rgb(value).map(lin);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const contrast = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
};
export const worst = (value, grounds) => Math.min(...grounds.map((ground) => contrast(value, ground)));

/** `part` of `top` over `base`, in sRGB like a browser composites. */
export const over = (top, base, part) => {
  const [t, b] = [rgb(top), rgb(base)];
  return hex(t.map((x, i) => x * part + b[i] * (1 - part)));
};

/** The nearest lightness to `value` whose contrast on every ground reaches `ratio`. */
export function readable(value, grounds, ratio) {
  if (worst(value, grounds) >= ratio) return value;
  const [L, C, H] = oklch(value);
  for (let step = 0.004; step < 1; step += 0.004) {
    const options = [L - step, L + step].filter((l) => l >= 0 && l <= 1).map((l) => from([l, C, H]));
    const found = options.find((option) => worst(option, grounds) >= ratio);
    if (found) return found;
  }
  throw new Error(`No lightness of ${value} reaches ${ratio} on ${grounds}`);
}
