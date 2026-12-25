// The Appearance Engine's only input. `source` is the brief, digit for digit. Everything else is composition:
// which colour leads in each role. scripts/build-tokens.mjs derives and checks the rest.
export const THEMES = {
  heritage: {
    name: { ar: "تراث ملكي", en: "Royal Heritage" },
    source: ["#344E41", "#6B705C", "#DDA15E"],
    light: { canvas: "#E8ECE3", surface: "#F6F8F2", chrome: "#344E41", action: "#344E41", accent: "#DDA15E" },
    dark: { canvas: "#121A16", surface: "#1C2822", chrome: "#0D1411", action: "#DDA15E", accent: "#DDA15E" },
    glow: "#F6C27F",
    materials: { stone: "#D9D6C7", wood: "#5B4733", metal: "#DDA15E", linen: "#6B705C", glass: "#A9C2B2", leaf: "#4C7259", paint: "#344E41" },
  },
  serenity: {
    name: { ar: "سكينة ناعمة", en: "Soft Serenity" },
    source: ["#F7F2E8", "#C9D5DF", "#D9A6B8"],
    light: { canvas: "#F7F2E8", surface: "#FDFBF6", chrome: "#C9D5DF", action: "#46596C", accent: "#D9A6B8" },
    dark: { canvas: "#171C22", surface: "#222A33", chrome: "#11161B", action: "#D9A6B8", accent: "#D9A6B8" },
    glow: "#F7D9C4",
    materials: { stone: "#EFE8DB", wood: "#A98C76", metal: "#D9B7A0", linen: "#D9A6B8", glass: "#C9D5DF", leaf: "#7F9A86", paint: "#7C93A6" },
  },
  cocoa: {
    name: { ar: "كاكاو فاخر", en: "Cocoa Prestige" },
    source: ["#E8D2B5", "#795846", "#352A29"],
    light: { canvas: "#EEDFC9", surface: "#FAF3E8", chrome: "#352A29", action: "#6B4B3B", accent: "#E8D2B5" },
    dark: { canvas: "#1C1615", surface: "#2A2221", chrome: "#15100F", action: "#E8D2B5", accent: "#C79E7C" },
    glow: "#FFD9A6",
    materials: { stone: "#E8D2B5", wood: "#5A3F33", metal: "#CDA678", linen: "#795846", glass: "#D6BFA8", leaf: "#6E7A58", paint: "#352A29" },
  },
  golden: {
    name: { ar: "الساعة الذهبية", en: "Golden Hour" },
    source: ["#9A7B5E", "#D9B98C", "#F3E7D3"],
    light: { canvas: "#F3E7D3", surface: "#FCF7ED", chrome: "#5A4634", action: "#76593E", accent: "#D9B98C" },
    dark: { canvas: "#1F1811", surface: "#2E241A", chrome: "#17110B", action: "#D9B98C", accent: "#D9B98C" },
    glow: "#FFD08A",
    materials: { stone: "#F3E7D3", wood: "#8A6747", metal: "#E3BC79", linen: "#D9B98C", glass: "#E6D3B3", leaf: "#7F845A", paint: "#7D634B" },
  },
  espresso: {
    name: { ar: "إسبريسو النخبة", en: "Espresso Elite" },
    source: ["#80513A", "#D8B28F", "#3B211A"],
    light: { canvas: "#F0E1D3", surface: "#FBF4EC", chrome: "#3B211A", action: "#80513A", accent: "#D8B28F" },
    dark: { canvas: "#1B0F0B", surface: "#2B1A14", chrome: "#130A07", action: "#D8B28F", accent: "#D8B28F" },
    glow: "#FFC48A",
    materials: { stone: "#E3CDB8", wood: "#4A2A1F", metal: "#D59C6A", linen: "#80513A", glass: "#D8B28F", leaf: "#6D7350", paint: "#5C382A" },
  },
  ocean: {
    name: { ar: "أناقة البحر", en: "Ocean Elegance" },
    source: ["#435B66", "#A76F6F", "#F4C2B2"],
    light: { canvas: "#E4EBEE", surface: "#F6F9F9", chrome: "#435B66", action: "#435B66", accent: "#F4C2B2" },
    dark: { canvas: "#121B20", surface: "#1D2A31", chrome: "#0D1418", action: "#F4C2B2", accent: "#C98B87" },
    glow: "#FFD0B8",
    materials: { stone: "#DCE3E3", wood: "#6A5348", metal: "#E0A890", linen: "#A76F6F", glass: "#9DB7C1", leaf: "#5E8079", paint: "#435B66" },
  },
};
