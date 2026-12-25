import { contrast, from, oklch, over, readable, rgb, worst } from "./colour.mjs";
import { THEMES } from "./palettes.mjs";

const AA = 4.6; // a little above 4.5 so that rounding never fails an audit
const UI = 3.1;
const STATUS = { good: 150, warn: 72, bad: 24 };

function derive(theme, mode) {
  const seed = theme[mode];
  const light = mode === "light";
  const hue = oklch(seed.canvas)[2];
  const { canvas, surface, chrome, action, accent } = seed;
  const raised = light ? over("#FFFFFF", surface, 0.7) : over("#FFFFFF", surface, 0.045);
  const sunken = light ? over(theme.source[1], canvas, 0.1) : over("#000000", canvas, 0.28);
  const grounds = [canvas, surface, raised, sunken];
  const ink = (h, c = 0.025) => from(light ? [0.26, c, h] : [0.94, c * 0.6, h]);
  const soft = (value) => over(value, surface, light ? 0.13 : 0.16);
  const text = readable(ink(hue, light ? 0.03 : 0.02), grounds, 9);
  const actionSoft = soft(action);
  const accentSoft = soft(accent);
  const pick = (ground) => {
    const [dark, pale] = [from([0.2, 0.03, hue]), from([0.985, 0.008, hue])];
    return contrast(dark, ground) > contrast(pale, ground) ? readable(dark, [ground], AA) : readable(pale, [ground], AA);
  };
  const tokens = {
    canvas,
    surface,
    raised,
    sunken,
    text,
    muted: readable(from(light ? [0.47, 0.028, hue] : [0.74, 0.02, hue]), [...grounds, actionSoft, accentSoft], AA),
    line: over(text, surface, light ? 0.13 : 0.14),
    edge: readable(from(light ? [0.6, 0.03, hue] : [0.55, 0.025, hue]), grounds, UI),
    action,
    "on-action": pick(action),
    "action-ink": readable(action, [...grounds, actionSoft], AA),
    "action-soft": actionSoft,
    accent,
    "on-accent": pick(accent),
    "accent-ink": readable(accent, [...grounds, accentSoft], AA),
    "accent-soft": accentSoft,
    focus: readable(light ? action : accent, grounds, UI),
    chrome,
    "chrome-ink": readable(pick(chrome), [chrome], 7),
    glow: theme.glow,
    shade: light ? from([0.3, 0.03, hue]) : "#000000",
  };
  tokens["chrome-soft"] = over(tokens["chrome-ink"], chrome, 0.12);
  tokens["chrome-muted"] = readable(over(tokens["chrome-ink"], chrome, 0.72), [chrome, tokens["chrome-soft"]], AA);
  for (const [name, angle] of Object.entries(STATUS)) {
    const base = from(light ? [0.5, 0.1, angle] : [0.76, 0.1, angle]);
    tokens[`${name}-soft`] = soft(base);
    tokens[name] = readable(base, [...grounds, tokens[`${name}-soft`]], AA);
  }
  // Charts are single-series almost everywhere. The second series is another source colour, a clear step of
  // lightness away from the first, because these palettes are too close in hue to rely on hue alone.
  tokens["chart-1"] = readable(action, [surface, raised, canvas], UI);
  const [L1, , h1] = oklch(tokens["chart-1"]);
  const other = [accent, ...theme.source].reduce((best, value) =>
    Math.abs(((oklch(value)[2] - h1 + 540) % 360) - 180) > Math.abs(((oklch(best)[2] - h1 + 540) % 360) - 180) ? value : best,
  );
  const [, c2, h2] = oklch(other);
  tokens["chart-2"] = readable(from([light ? Math.min(L1 + 0.2, 0.62) : L1 - 0.2, Math.max(c2, 0.045), h2]), [surface, raised, canvas], UI);
  tokens["chart-3"] = tokens.edge;
  const shade = (value, by) => (light ? value : from([oklch(value)[0] * by, oklch(value)[1], oklch(value)[2]]));
  const materials = Object.fromEntries(
    Object.entries(theme.materials).map(([name, value]) => [name, name === "metal" ? value : shade(value, 0.82)]),
  );
  return { tokens, materials };
}

export const MODES = ["light", "dark"];
export const ALL = Object.fromEntries(
  Object.entries(THEMES).map(([id, theme]) => [
    id,
    { ...theme, ...Object.fromEntries(MODES.map((mode) => [mode, { ...theme[mode], ...derive(theme, mode) }])) },
  ]),
);

/** Every pair the interface actually uses, with the ratio it needs. Shared by the build, the tests and the report. */
export const PAIRS = [
  ...["canvas", "surface", "raised", "sunken"].flatMap((ground) => [
    ["text", ground, 7],
    ["muted", ground, 4.5],
    ["action-ink", ground, 4.5],
    ["accent-ink", ground, 4.5],
    ["good", ground, 4.5],
    ["warn", ground, 4.5],
    ["bad", ground, 4.5],
    ["edge", ground, 3],
    ["focus", ground, 3],
  ]),
  ["text", "action-soft", 4.5],
  ["muted", "action-soft", 4.5],
  ["action-ink", "action-soft", 4.5],
  ["text", "accent-soft", 4.5],
  ["muted", "accent-soft", 4.5],
  ["accent-ink", "accent-soft", 4.5],
  ["good", "good-soft", 4.5],
  ["warn", "warn-soft", 4.5],
  ["bad", "bad-soft", 4.5],
  ["on-action", "action", 4.5],
  ["on-accent", "accent", 4.5],
  ["chrome-ink", "chrome", 7],
  ["chrome-ink", "chrome-soft", 4.5],
  ["chrome-muted", "chrome", 4.5],
  ["chart-1", "surface", 3],
  ["chart-2", "surface", 3],
  ["chart-3", "surface", 3],
];

/** Text on glass, over the darkest and lightest thing that can pass behind it. */
export const GLASS = 0.86;
export const onGlass = (tokens) =>
  worst(tokens.text, [over(tokens.surface, "#000000", GLASS), over(tokens.surface, "#FFFFFF", GLASS)]);
export const triplet = (value) => rgb(value).map((x) => Math.round(x * 255)).join(" ");
export { contrast };
