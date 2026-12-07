import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import EstadoVacio from "../src/componentes/EstadoVacio";

describe("EstadoVacio", () => {
  it("muestra titulo, mensaje y el comando en codigo", () => {
    render(<EstadoVacio titulo="Aún no hay métricas" mensaje="No existe el archivo." comando="python -m ia5 evaluate" />);
    expect(screen.getByRole("heading", { name: "Aún no hay métricas" })).toBeInTheDocument();
    expect(screen.getByText("No existe el archivo.")).toBeInTheDocument();
    expect(screen.getByText("python -m ia5 evaluate", { selector: "code" })).toBeInTheDocument();
  });

  it("sin comando no dibuja la linea del comando", () => {
    render(<EstadoVacio titulo="Vacío" mensaje="Nada por aquí." />);
    expect(screen.queryByText(/Comando/)).not.toBeInTheDocument();
  });
});
