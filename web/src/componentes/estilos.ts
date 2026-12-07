// Un solo estilo de boton, campo y panel (web/DESIGN.md). Los colores son tokens, nunca hex.
export const boton =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border border-acento bg-acento px-5 py-2 font-semibold text-acento-texto transition-colors duration-estado hover:bg-texto hover:border-texto disabled:border-linea disabled:bg-hundido disabled:text-texto-suave";
export const botonSecundario =
  "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-md border border-borde bg-superficie px-5 py-2 font-semibold text-texto transition-colors duration-estado hover:bg-hundido disabled:border-linea disabled:text-texto-suave";
export const campo =
  "min-h-[44px] w-full rounded-md border border-borde bg-superficie px-3 py-2 text-texto disabled:bg-hundido disabled:text-texto-suave";
export const etiqueta = "mb-1 block text-sm font-semibold text-texto";
export const panel = "rounded-lg border border-linea bg-superficie p-6";
export const textoSuave = "text-sm text-texto-suave";
