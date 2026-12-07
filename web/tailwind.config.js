/** Tokens de web/DESIGN.md; los valores viven en variables CSS de src/index.css. */
const token = (nombre) => `var(--color-${nombre})`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    colors: {
      transparent: "transparent",
      current: "currentColor",
      ...Object.fromEntries(
        [
          "fondo", "superficie", "hundido", "texto", "texto-suave", "acento", "acento-texto", "acento-suave",
          "borde", "linea", "con-error", "con-error-fondo", "sin-error", "sin-error-fondo", "foco", "marca",
          "aviso", "aviso-fondo", "matriz-0", "matriz-1", "matriz-2", "matriz-3",
        ].map((n) => [n, token(n)]),
      ),
    },
    // Ningún texto por debajo de 15 px (legible en grabación a 1080p).
    fontSize: {
      sm: ["0.9375rem", "1.4"],
      base: ["1.0625rem", "1.6"],
      lg: ["1.25rem", "1.3"],
      xl: ["1.5rem", "1.25"],
      "2xl": ["2.25rem", "1.15"],
    },
    borderRadius: { none: "0", sm: "4px", md: "8px", lg: "12px", full: "9999px" },
    boxShadow: { none: "none" },
    fontFamily: {
      titulo: ['"Iowan Old Style"', '"Palatino Linotype"', "Georgia", "serif"],
      cuerpo: ['"Segoe UI Variable Text"', '"Segoe UI"', "system-ui", "sans-serif"],
      dato: ['"Cascadia Mono"', "Consolas", "ui-monospace", "monospace"],
    },
    extend: {
      maxWidth: { contenido: "72rem" },
      transitionDuration: { estado: "120ms" },
    },
  },
  plugins: [],
};
