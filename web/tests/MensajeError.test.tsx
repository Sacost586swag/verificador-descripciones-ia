import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ErrorApi } from "../src/api/cliente";
import MensajeError from "../src/componentes/MensajeError";

describe("MensajeError", () => {
  it("anuncia el mensaje del servidor con role alert", () => {
    render(<MensajeError error={new ErrorApi("El perfil expiró; vuelva a subir el archivo", 404)} />);
    expect(screen.getByRole("alert")).toHaveTextContent("El perfil expiró; vuelva a subir el archivo");
  });

  it("no inventa texto: muestra exactamente el mensaje recibido", () => {
    render(<MensajeError error={new ErrorApi("No se pudo contactar con la API local", 0)} />);
    expect(screen.getByRole("alert").textContent).toBe("No se pudo contactar con la API local");
  });
});
