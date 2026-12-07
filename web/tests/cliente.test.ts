import { afterEach, describe, expect, it, vi } from "vitest";
import { ErrorApi, obtenerMetricas, verificar } from "../src/api/cliente";

function respuesta(estado: number, cuerpo: unknown, comoJson = true): Response {
  return {
    ok: estado >= 200 && estado < 300,
    status: estado,
    json: () => (comoJson ? Promise.resolve(cuerpo) : Promise.reject(new SyntaxError("no es JSON"))),
  } as Response;
}

const peticion = { familia_id: "f", columna: "c", descripcion: "d", verificador: "mejor" } as const;

afterEach(() => vi.unstubAllGlobals());

describe("cliente API", () => {
  it("503 con detalle lanza ErrorApi con el texto del servidor", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respuesta(503, { detalle: "Entrene los modelos con python -m ia5 train" })));
    const error = await verificar(peticion).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ErrorApi);
    expect((error as ErrorApi).message).toBe("Entrene los modelos con python -m ia5 train");
    expect((error as ErrorApi).estado).toBe(503);
  });

  it("respuesta sin JSON o sin red da el mensaje de API local", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respuesta(502, null, false)));
    await expect(verificar(peticion)).rejects.toThrow("No se pudo contactar con la API local");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fallo de red")));
    await expect(verificar(peticion)).rejects.toThrow("No se pudo contactar con la API local");
  });

  it("obtenerMetricas con 404 devuelve estado vacio con el texto del servidor", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respuesta(404, { detalle: "Ejecute python -m ia5 evaluate" })));
    expect(await obtenerMetricas()).toEqual({ tipo: "vacio", mensaje: "Ejecute python -m ia5 evaluate" });
  });

  it("obtenerMetricas con 200 devuelve los datos tal cual", async () => {
    const datos = { datos_origen: "real" };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respuesta(200, datos)));
    expect(await obtenerMetricas()).toEqual({ tipo: "ok", datos });
  });
});
