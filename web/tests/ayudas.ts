import { vi } from "vitest";

export interface RespuestaSimulada {
  estado?: number;
  cuerpo?: unknown;
}
export type Manejador = (metodo: string, url: string, init?: RequestInit) => RespuestaSimulada | Promise<RespuestaSimulada>;

/** Sustituye `fetch` por un manejador local. Nunca hay red. */
export function simularApi(manejador: Manejador) {
  const simulado = vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit) => {
    const r = await manejador((init?.method ?? "GET").toUpperCase(), String(entrada), init);
    const estado = r.estado ?? 200;
    return { ok: estado >= 200 && estado < 300, status: estado, json: () => Promise.resolve(r.cuerpo) } as Response;
  });
  vi.stubGlobal("fetch", simulado);
  return simulado;
}

export function diferido<T>() {
  let resolver!: (v: T) => void;
  const promesa = new Promise<T>((r) => (resolver = r));
  return { promesa, resolver };
}

export const SALUD = {
  version: "0.1.0",
  modelos: ["mejor", "arbol_decision", "random_forest", "reglas"],
  hay_metricas: false,
  generacion_disponible: true,
  datos_origen: "real",
};
