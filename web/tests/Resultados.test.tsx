import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import Resultados from "../src/vistas/Resultados";
import type { Metricas, MetricasModelo } from "../src/tipos/api";
import { simularApi } from "./ayudas";

const clase = (p: number | null, r: number | null, f: number | null, s: number) => ({ precision: p, recall: r, f1: f, soporte: s });
function modelo(f1: number | null): MetricasModelo {
  return {
    accuracy: 0.85,
    por_clase: { sin_error: clase(0.9, 0.8, 0.85, 10), con_error: clase(0.8, 0.9, f1, 10) },
    macro: { precision: 0.85, recall: 0.85, f1: 0.85 },
    matriz: { etiquetas: ["sin_error", "con_error"], absoluta: [[8, 2], [1, 9]], normalizada: [[0.8, 0.2], [0.1, 0.9]] },
    ic95: { "con_error.f1": [0.7, 0.95], accuracy: null },
    indefinidas: [],
  };
}
// Numeros inventados SOLO para probar la vista; nunca vienen de reports/.
const FIXTURE_METRICAS: Metricas = {
  meta: { parcial: true, generado_utc: "2000-01-01T00:00:00Z", cobertura_anotacion: 0.5 },
  test: { mayoritaria: modelo(0), reglas: modelo(0.7), random_forest: modelo(0.88) },
  comparacion: { ml_supera_reglas: true, ic_excluye_cero: false, diferencia_f1: 0.18 },
  tasas_error: { anotacion: { por_modelo: { modelo_a: { tasa: 0.3, ic95: [0.2, 0.4] }, modelo_b: 0.1 } } },
  reglas_por_tipo: { CIFRAS: { precision: 0.9, recall: null, soporte: 12 } },
  datos_origen: "real",
};

afterEach(() => vi.unstubAllGlobals());

describe("Resultados", () => {
  it("con 404 muestra el estado vacio con el comando y ninguna cifra", async () => {
    simularApi(() => ({ estado: 404, cuerpo: { detalle: "No hay métricas. Ejecute python -m ia5 evaluate" } }));
    const { container } = render(<Resultados />);
    expect(await screen.findByText("python -m ia5 evaluate", { selector: "code" })).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    const texto = (container.textContent ?? "").replaceAll("python -m ia5 evaluate", "");
    expect(texto).not.toMatch(/\d/);
  });

  it("muestra matriz, metricas, comparacion y aviso de parcial con los datos de la API", async () => {
    simularApi(() => ({ cuerpo: FIXTURE_METRICAS }));
    render(<Resultados />);
    expect(await screen.findByText(/Resultados parciales/)).toBeInTheDocument();
    expect(screen.getAllByText("Etiqueta predicha").length).toBeGreaterThan(0);
    const comparacion = screen.getByRole("region", { name: "Comparación con las líneas base" });
    expect(within(comparacion).getByText("ml_supera_reglas").closest("dt")?.nextElementSibling).toHaveTextContent("Sí");
    expect(within(comparacion).getByText("ic_excluye_cero").closest("dt")?.nextElementSibling).toHaveTextContent("No");
    expect(screen.getAllByText("indefinida").length).toBeGreaterThan(0);
  });

  it("con datos_origen fixture no muestra matriz ni cifras y avisa", async () => {
    simularApi(() => ({ cuerpo: { ...FIXTURE_METRICAS, datos_origen: "fixture" } }));
    render(<Resultados />);
    expect(await screen.findByText("Las métricas son de prueba y no se muestran")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("EJEMPLO DE PRUEBA");
  });

  it("fail-closed: cualquier datos_origen distinto de real bloquea las metricas", async () => {
    simularApi(() => ({ cuerpo: { ...FIXTURE_METRICAS, datos_origen: "desconocido" } }));
    render(<Resultados />);
    expect(await screen.findByText(/no se muestran/)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("metricas sin el nucleo esperado dan estado de error, no pantalla en blanco", async () => {
    const { test: _t, ...sinTest } = FIXTURE_METRICAS;
    simularApi(() => ({ cuerpo: sinTest }));
    render(<Resultados />);
    expect(await screen.findByRole("alert")).toHaveTextContent("no tiene el formato esperado");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("una matriz mal formada tambien es error de formato", async () => {
    const roto = { ...FIXTURE_METRICAS, test: { reglas: { ...modelo(0.7), matriz: { etiquetas: ["sin_error", "con_error"], absoluta: [[1]], normalizada: [] } } } };
    simularApi(() => ({ cuerpo: roto }));
    render(<Resultados />);
    expect(await screen.findByRole("alert")).toHaveTextContent("no tiene el formato esperado");
  });

  it("ic95 anidado como en spec 04 se muestra sin NaN y null como indefinida", async () => {
    const anidado = { ...modelo(0.88), ic95: { accuracy: [0.8, 0.9], por_clase: { con_error: { f1: [0.7, 0.95], recall: null } }, macro: { f1: [0.6, 0.8] } } };
    simularApi(() => ({ cuerpo: { ...FIXTURE_METRICAS, test: { random_forest: anidado } } }));
    const { container } = render(<Resultados />);
    expect(await screen.findByText("por_clase / con_error / f1")).toBeInTheDocument();
    expect(screen.getByText("[0,7; 0,95]")).toBeInTheDocument();
    expect(container.textContent).not.toContain("NaN");
  });

  it("cambia de modelo con el selector", async () => {
    simularApi(() => ({ cuerpo: FIXTURE_METRICAS }));
    const user = userEvent.setup();
    render(<Resultados />);
    const selector = await screen.findByLabelText("Modelo");
    await user.selectOptions(selector, "reglas");
    expect(screen.getAllByRole("table", { name: /reglas/ }).length).toBeGreaterThan(0);
  });

  it("no importa datos de prueba: su codigo fuente no menciona FIXTURE ni tests/", () => {
    for (const archivo of ["vistas/Resultados", "componentes/MatrizConfusion", "componentes/TablaMetricas", "componentes/BarrasTasa"]) {
      const fuente = readFileSync(`src/${archivo}.tsx`, "utf8");
      expect(fuente, archivo).not.toMatch(/FIXTURE|tests\//);
    }
  });
});
