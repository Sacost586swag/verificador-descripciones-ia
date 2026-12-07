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

  it("las pestanas se recorren con Tab y se activan con Enter; el primer Tab va al salto de contenido", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.tab();
    expect(screen.getByRole("link", { name: "Saltar al contenido" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("link", { name: "Verificar" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("link", { name: "Resultados" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(window.location.hash).toBe("#/resultados");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Resultados");
    expect(screen.getByRole("link", { name: "Resultados" })).toHaveAttribute("aria-current", "page");
    await user.tab();
    expect(screen.getByRole("link", { name: "Anotar" })).toHaveFocus();
  });

  it("con salud fixture muestra un solo banner EJEMPLO DE PRUEBA, fijo", async () => {
    simularApi((_m, url) => (url === "/api/salud" ? { cuerpo: { ...SALUD, datos_origen: "fixture" } } : { cuerpo: [] }));
    render(<App />);
    const banner = (await screen.findByText(/EJEMPLO DE PRUEBA/)).closest("[role=status]");
    expect(banner).not.toBeNull();
    expect(banner).toHaveClass("sticky");
    expect(screen.getAllByText(/EJEMPLO DE PRUEBA/)).toHaveLength(1);
  });

  it("con salud real no muestra el banner", async () => {
    render(<App />);
    await screen.findByText("El corpus está vacío");
    expect(screen.queryByText(/EJEMPLO DE PRUEBA/)).not.toBeInTheDocument();
  });
});
