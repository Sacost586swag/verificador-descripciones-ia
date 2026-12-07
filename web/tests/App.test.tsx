import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { SALUD, simularApi } from "./ayudas";

describe("App", () => {
  beforeEach(() => {
    window.location.hash = "";
    simularApi((_m, url) => (url === "/api/salud" ? { cuerpo: SALUD } : url === "/api/metricas" ? { estado: 404, cuerpo: { detalle: "Sin métricas." } } : { cuerpo: [] }));
  });
  afterEach(() => vi.unstubAllGlobals());

  it("muestra tres enlaces de navegacion accesibles por rol", () => {
    render(<App />);
    const nombres = within(screen.getByRole("navigation", { name: "Vistas" })).getAllByRole("link").map((a) => a.textContent);
    expect(nombres).toEqual(["Verificar", "Resultados", "Anotar"]);
  });

  it("cambia de vista con el hash", async () => {
    render(<App />);
    await userEvent.click(screen.getByRole("link", { name: "Resultados" }));
    expect(window.location.hash).toBe("#/resultados");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Resultados");
    await userEvent.click(screen.getByRole("link", { name: "Anotar" }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Anotar");
  });
});
