import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import FragmentoResaltado from "../src/componentes/FragmentoResaltado";

// Posiciones en puntos de codigo, como las calcula Python.
function frag(descripcion: string, texto: string, tipo: "CIFRAS" | "UNIDADES" | "RANGO_FECHAS" = "CIFRAS") {
  const inicio = Array.from(descripcion.slice(0, descripcion.indexOf(texto))).length;
  return { texto, inicio, fin: inicio + Array.from(texto).length, tipo };
}
const marcas = () => Array.from(document.querySelectorAll("mark")).map((m) => m.textContent);

describe("FragmentoResaltado", () => {
  it("resalta varios fragmentos con tildes en el texto exacto", () => {
    const d = "La columna «año» va de 2015 a 2020 y se mide en kilómetros.";
    render(<FragmentoResaltado descripcion={d} fragmentos={[frag(d, "2015 a 2020", "RANGO_FECHAS"), frag(d, "kilómetros", "UNIDADES")]} />);
    expect(marcas()).toEqual(["2015 a 2020", "kilómetros"]);
  });

  it("con un caracter fuera del plano basico antes, el mark contiene exactamente el texto", () => {
    const d = "𝟙 el máximo es 42 unidades";
    render(<FragmentoResaltado descripcion={d} fragmentos={[frag(d, "máximo es 42")]} />);
    expect(marcas()).toEqual(["máximo es 42"]);
  });

  it("une fragmentos solapados en un solo mark", () => {
    const d = "El valor máximo es 1500 dólares.";
    render(<FragmentoResaltado descripcion={d} fragmentos={[frag(d, "máximo es 1500"), frag(d, "es 1500 dólares", "UNIDADES")]} />);
    expect(marcas()).toEqual(["máximo es 1500 dólares"]);
  });

  it("ignora offsets fuera de rango y lo avisa", () => {
    render(<FragmentoResaltado descripcion="corta" fragmentos={[{ texto: "x", inicio: 3, fin: 99, tipo: "CIFRAS" }]} />);
    expect(marcas()).toEqual([]);
    expect(screen.getByRole("note")).toHaveTextContent("1 fragmento fuera de rango");
  });

  it("anuncia el tipo de error a lector de pantalla fuera del mark", () => {
    const d = "Mide 12 metros.";
    render(<FragmentoResaltado descripcion={d} fragmentos={[frag(d, "12 metros", "UNIDADES")]} />);
    expect(screen.getByText(/Unidades/)).toHaveClass("sr-only");
    expect(document.querySelector("mark")?.textContent).toBe("12 metros");
  });
});
