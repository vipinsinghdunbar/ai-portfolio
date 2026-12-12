/** Design tokens as data, mirrored in styles.css. The contrast test keeps them honest. */
export const lightTokens = {
  ink: "#1d2430",
  inkMuted: "#5b6573",
  primary: "#2563c9",
  primaryInk: "#ffffff",
  navy: "#16304f",
  surface: "#ffffff",
  surfaceAlt: "#f5f7fa",
  border: "#d5dbe3",
  success: "#1e7f4f",
  warning: "#9a5b00",
  danger: "#b42318",
} as const;

export const darkTokens: Record<keyof typeof lightTokens, string> = {
  ink: "#e6eaf0",
  inkMuted: "#a7b0bd",
  primary: "#7aa7f0",
  primaryInk: "#0f1722",
  navy: "#0b1828",
  surface: "#121821",
  surfaceAlt: "#1a222d",
  border: "#344050",
  success: "#5cc48f",
  warning: "#e6a645",
  danger: "#f28b82",
};

export type TokenName = keyof typeof lightTokens;

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

/** WCAG 2.x relative luminance of a #rrggbb colour. */
export function luminance(hex: string): number {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) throw new Error(`not a #rrggbb colour: ${hex}`);
  const [r, g, b] = [m[1], m[2], m[3]].map((x) => channel(parseInt(x ?? "0", 16)));
  return 0.2126 * (r ?? 0) + 0.7152 * (g ?? 0) + 0.0722 * (b ?? 0);
}

/** WCAG contrast ratio between two colours (1 to 21). */
export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return ((hi ?? 0) + 0.05) / ((lo ?? 0) + 0.05);
}
