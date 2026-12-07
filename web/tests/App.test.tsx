import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import App from "../src/App";

describe("App", () => {
  beforeEach(() => {
    window.location.hash = "";
  });

  it("muestra tres enlaces de navegacion accesibles por rol", () => {
    render(<App />);
    const nombres = screen.getAllByRole("link").map((a) => a.textContent);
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
