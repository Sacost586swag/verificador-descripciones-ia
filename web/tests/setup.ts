import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

/** Llamadas a fetch que ninguna prueba simuló. Toda prueba falla si queda alguna. */
export const llamadasBloqueadas: string[] = [];

beforeEach(() => {
  llamadasBloqueadas.length = 0;
  vi.stubGlobal("fetch", (entrada: RequestInfo | URL) => {
    llamadasBloqueadas.push(String(entrada));
    return Promise.reject(new TypeError("fetch real bloqueado: simule la API con simularApi"));
  });
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  if (llamadasBloqueadas.length > 0) {
    throw new Error(`Llamadas a fetch sin simular: ${llamadasBloqueadas.join(", ")}`);
  }
});
