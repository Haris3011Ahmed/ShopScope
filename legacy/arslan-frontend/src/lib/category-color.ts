/** Deterministic gradient pair per category name, so badges are visually
 *  distinct without needing a stored color field. */
const PALETTE: [string, string][] = [
  ["#e0923e", "#c2603a"], // amber/terracotta
  ["#3f8f5c", "#2f6b46"], // green
  ["#7c5cff", "#c2437a"], // violet/magenta
  ["#3b82f6", "#06b6d4"], // blue/cyan
  ["#d4a853", "#b8863a"], // gold
  ["#e05c7a", "#a33e5c"], // rose
];

function hashString(s: string) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

export function categoryColors(name: string): [string, string] {
  const idx = hashString(name) % PALETTE.length;
  return PALETTE[idx];
}
