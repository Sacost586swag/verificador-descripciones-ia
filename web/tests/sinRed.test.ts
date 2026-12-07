import { describe, expect, it } from "vitest";
import { llamadasBloqueadas } from "./setup";

describe("sin red", () => {
  it("un fetch no simulado se rechaza y queda registrado (la prueba que lo hiciera fallaria)", async () => {
    await expect(fetch("/api/salud")).rejects.toThrow("fetch real bloqueado");
    expect(llamadasBloqueadas).toEqual(["/api/salud"]);
    llamadasBloqueadas.length = 0; // lo esperado aqui; otra prueba que no lo limpie falla en afterEach
  });

  it("simularApi sustituye el fetch bloqueado sin dejar llamadas pendientes", async () => {
    const { simularApi } = await import("./ayudas");
    simularApi(() => ({ cuerpo: { ok: true } }));
    expect(await (await fetch("/api/x")).json()).toEqual({ ok: true });
    expect(llamadasBloqueadas).toEqual([]);
  });
});
