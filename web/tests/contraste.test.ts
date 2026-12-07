import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

const diseno = readFileSync("DESIGN.md", "utf8").replace(/\r\n/g, "\n");
const css = readFileSync("src/index.css", "utf8").replace(/\r\n/g, "\n");

function colores(): Record<string, string> {
  const bloque = /^colors:\n((?:  [a-z0-9-]+: "#[0-9A-Fa-f]{6}"\n)+)/m.exec(diseno);
  if (!bloque?.[1]) throw new Error("DESIGN.md sin bloque colors");
  return Object.fromEntries([...bloque[1].matchAll(/([a-z0-9-]+): "(#[0-9A-Fa-f]{6})"/g)].map((m) => [m[1]!, m[2]!]));
}

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function razon(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort((x, y) => y - x) as [number, number];
  return (claro + 0.05) / (oscuro + 0.05);
}

const pares = [...diseno.matchAll(/^\| ([a-z0-9-]+) \| ([a-z0-9-]+) \| [^|]+ \| (\d(?:\.\d)?) \| (\d+\.\d+) \|$/gm)].map(
  (m) => ({ fg: m[1]!, bg: m[2]!, minimo: Number(m[3]), medido: Number(m[4]) }),
);
const paleta = colores();

describe("contraste de DESIGN.md", () => {
  it("declara pares y los dos umbrales (texto y bordes o foco)", () => {
    expect(pares.length).toBeGreaterThanOrEqual(20);
    expect(new Set(pares.map((p) => p.minimo))).toEqual(new Set([4.5, 3]));
  });

  it.each(pares)("$fg sobre $bg cumple $minimo:1 y coincide con lo medido", ({ fg, bg, minimo, medido }) => {
    const [a, b] = [paleta[fg], paleta[bg]];
    expect(a, `token ${fg}`).toBeDefined();
    expect(b, `token ${bg}`).toBeDefined();
    const r = razon(a!, b!);
    expect(r).toBeGreaterThanOrEqual(minimo);
    expect(Math.abs(r - medido)).toBeLessThan(0.01);
  });

  it("las variables CSS de index.css coinciden con DESIGN.md", () => {
    for (const [nombre, hex] of Object.entries(paleta)) {
      const m = new RegExp(`--color-${nombre}:\\s*(#[0-9A-Fa-f]{6});`).exec(css);
      expect(m?.[1]?.toLowerCase(), `--color-${nombre}`).toBe(hex.toLowerCase());
    }
  });
});
