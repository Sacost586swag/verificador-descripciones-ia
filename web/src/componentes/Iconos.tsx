// Iconos dibujados en SVG, un solo trazo (nunca glifos Unicode).
const base = { width: 20, height: 20, viewBox: "0 0 20 20", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;

export const IconoCruz = () => (
  <svg {...base}><path d="M5 5l10 10M15 5L5 15" /></svg>
);
export const IconoCheck = () => (
  <svg {...base}><path d="M4 10.5l4 4 8-9" /></svg>
);
export const IconoAviso = () => (
  <svg {...base}><path d="M10 3l8 14H2L10 3z" /><path d="M10 8v4M10 14.5v.5" /></svg>
);
