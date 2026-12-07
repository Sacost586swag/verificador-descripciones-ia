import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import LimiteError from "../src/componentes/LimiteError";

function Roto(): never {
  throw new Error("fallo de render");
}

describe("LimiteError", () => {
  it("muestra un aviso en espanol en lugar de la pantalla en blanco", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    render(<LimiteError><Roto /></LimiteError>);
    expect(screen.getByRole("alert")).toHaveTextContent("error inesperado");
    expect(screen.getByRole("button", { name: "Recargar la página" })).toBeInTheDocument();
    vi.restoreAllMocks();
  });

  it("sin fallo muestra a sus hijos", () => {
    render(<LimiteError><p>contenido</p></LimiteError>);
    expect(screen.getByText("contenido")).toBeInTheDocument();
  });
});
