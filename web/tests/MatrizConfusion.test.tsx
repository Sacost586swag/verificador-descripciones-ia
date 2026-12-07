import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import MatrizConfusion from "../src/componentes/MatrizConfusion";
import type { MatrizConfusion as Matriz } from "../src/tipos/api";

// Matriz hecha a mano para probar el componente; no son resultados del experimento.
const FIXTURE_MATRIZ: Matriz = {
  etiquetas: ["sin_error", "con_error"],
  absoluta: [[8, 2], [1, 9]],
  normalizada: [[0.8, 0.2], [0.1, 0.9]],
};

describe("MatrizConfusion", () => {
  it("rotula los ejes con los textos exactos y ordena las clases", () => {
    render(<MatrizConfusion matriz={FIXTURE_MATRIZ} modo="absoluta" titulo="Prueba" />);
    expect(screen.getByText("Etiqueta real (anotación manual)")).toBeInTheDocument();
    expect(screen.getByText("Etiqueta predicha")).toBeInTheDocument();
    const columnas = screen.getAllByRole("columnheader").map((c) => c.textContent);
    expect(columnas.filter((t) => t === "sin_error" || t === "con_error")).toEqual(["sin_error", "con_error"]);
    const filas = screen.getAllByRole("rowheader").map((c) => c.textContent);
    expect(filas.filter((t) => t === "sin_error" || t === "con_error")).toEqual(["sin_error", "con_error"]);
  });

  it("escribe el numero absoluto en cada celda", () => {
    render(<MatrizConfusion matriz={FIXTURE_MATRIZ} modo="absoluta" titulo="Prueba" />);
    const celdas = screen.getAllByRole("cell").map((c) => c.textContent);
    expect(celdas).toEqual(["8", "2", "1", "9"]);
  });

  it("escribe el valor normalizado por fila en cada celda", () => {
    render(<MatrizConfusion matriz={FIXTURE_MATRIZ} modo="normalizada" titulo="Prueba" />);
    expect(screen.getAllByRole("cell").map((c) => c.textContent)).toEqual(["0,8", "0,2", "0,1", "0,9"]);
  });

  it("una fila normalizada null muestra raya con la etiqueta sin datos en esta fila", () => {
    const m: Matriz = { ...FIXTURE_MATRIZ, absoluta: [[0, 0], [1, 9]], normalizada: [[null, null], [0.1, 0.9]] };
    render(<MatrizConfusion matriz={m} modo="normalizada" titulo="Prueba" />);
    const sin = screen.getAllByRole("img", { name: "sin datos en esta fila" });
    expect(sin).toHaveLength(2);
    expect(sin[0]).toHaveTextContent("—");
    expect(screen.queryByText("0")).not.toBeInTheDocument();
  });

  it("modo ambas dibuja las dos tablas con su pie", () => {
    render(<MatrizConfusion matriz={FIXTURE_MATRIZ} modo="ambas" titulo="Prueba" />);
    const tablas = screen.getAllByRole("table");
    expect(tablas).toHaveLength(2);
    expect(within(tablas[0]!).getByText(/absoluta/i)).toBeInTheDocument();
    expect(within(tablas[1]!).getByText(/normalizada/i)).toBeInTheDocument();
  });
});
