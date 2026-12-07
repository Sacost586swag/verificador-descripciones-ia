import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import Verificar from "../src/vistas/Verificar";
import type { RespuestaVerificar } from "../src/tipos/api";
import { diferido, SALUD, simularApi, type Manejador, type RespuestaSimulada } from "./ayudas";

const COLUMNAS = [
  { clave: "precio", nombre_original: "PRECIO", tipo_logico: "numerico", es_codigo: false, pct_nulos: 0, n_unicos: 40 },
  { clave: "canton", nombre_original: "CANTON", tipo_logico: "categorico", es_codigo: true, pct_nulos: 12.5, n_unicos: 5 },
];
const GUARDADAS = [
  { id_descripcion: "d1", modelo_alias: "modelo_a", descripcion: "El precio máximo es 5000 dólares.", datos_origen: "real" },
  { id_descripcion: "d2", modelo_alias: "modelo_b", descripcion: "Ejemplo de prueba del precio.", datos_origen: "fixture" },
];
const RESPUESTA: RespuestaVerificar = {
  etiqueta: "con_error",
  probabilidad: 0.83,
  umbral: 0.5,
  verificador: "random_forest",
  reglas: [
    {
      tipo: "CIFRAS", regla_id: "cifras_maximo", activada: true, evaluable: true,
      fragmentos: [{ texto: "5000 dólares", inicio: 20, fin: 32 }],
      valor_citado: "5000", valor_esperado: "4200", explicacion: "El máximo del perfil es 4200.",
    },
    { tipo: "UNIDADES", regla_id: "unidad_usd", activada: false, evaluable: false, fragmentos: [], valor_citado: null, valor_esperado: null, explicacion: "Unidad no confirmada." },
  ],
  features: { x_longitud: 33, x_pct_nulos: 0 },
  advertencias: ["unidad no confirmada"],
  datos_origen: "real",
};

function api(extra: Manejador = () => ({ estado: 404, cuerpo: { detalle: "no simulado" } }), salud: object = SALUD) {
  return simularApi((m, url, init) => {
    if (url === "/api/salud") return { cuerpo: salud };
    if (url === "/api/corpus") return { cuerpo: [{ familia_id: "fam1", archivo_id: "a1", n_filas: 100, n_columnas: 2 }] };
    if (url === "/api/perfiles/corpus%3Afam1%3Aa1/columnas") return { cuerpo: COLUMNAS };
    if (url.startsWith("/api/descripciones?")) return { cuerpo: GUARDADAS };
    return extra(m, url, init);
  });
}

async function prepararColumna(user: ReturnType<typeof userEvent.setup>) {
  render(<Verificar />);
  await user.selectOptions(await screen.findByLabelText("Tabla"), "fam1");
  await user.selectOptions(await screen.findByLabelText("Columna"), "precio");
}

afterEach(() => vi.unstubAllGlobals());

describe("Verificar", () => {
  it("pide las columnas del corpus con perfil_id corpus:familia:archivo", async () => {
    const f = api();
    const user = userEvent.setup();
    await prepararColumna(user);
    expect(f).toHaveBeenCalledWith("/api/perfiles/corpus%3Afam1%3Aa1/columnas", undefined);
  });

  it("con un CSV subido, Generar esta deshabilitado y explica que solo opera con tablas del corpus", async () => {
    api((_m, url) => (url === "/api/perfil" ? { cuerpo: { perfil_id: "p1", n_filas: 3, n_columnas: 2, columnas: COLUMNAS, excluidas: [] } } : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    render(<Verificar />);
    await user.click(await screen.findByRole("radio", { name: "Subir CSV" }));
    await user.upload(screen.getByLabelText("Archivo CSV"), new File(["a,b"], "datos.csv", { type: "text/csv" }));
    await user.click(screen.getByRole("button", { name: "Cargar archivo" }));
    await user.selectOptions(await screen.findByLabelText("Columna"), "precio");
    await user.type(screen.getByLabelText("Modelo generador"), "modelo_a");
    const boton = screen.getByRole("button", { name: "Generar" });
    expect(boton).toBeDisabled();
    expect(boton).toHaveAccessibleDescription(/solo opera con tablas del corpus/i);
  });

  it("con generacion no disponible, Generar esta deshabilitado y el motivo se asocia", async () => {
    api(undefined, { ...SALUD, generacion_disponible: false });
    const user = userEvent.setup();
    await prepararColumna(user);
    const boton = screen.getByRole("button", { name: "Generar" });
    expect(boton).toBeDisabled();
    expect(boton).toHaveAccessibleDescription(/no está disponible/i);
  });

  it("503 al generar muestra el mensaje y la vista sigue usable", async () => {
    api((_m, url) => (url === "/api/descripciones/generar" ? { estado: 503, cuerpo: { detalle: "Sin claves: elija una descripción guardada." } } : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    await prepararColumna(user);
    await user.type(screen.getByLabelText("Modelo generador"), "modelo_a");
    await user.click(screen.getByRole("button", { name: "Generar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sin claves: elija una descripción guardada.");
    const area = screen.getByLabelText("Descripción");
    await user.type(area, "texto propio");
    expect(area).toHaveValue("texto propio");
  });

  it("404 de perfil expirado muestra el mensaje y conserva la descripcion escrita", async () => {
    api((_m, url) => (url === "/api/verificar" ? { estado: 404, cuerpo: { detalle: "El perfil expiró; vuelva a subir el archivo" } } : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    await prepararColumna(user);
    await user.type(screen.getByLabelText("Descripción"), "Mi descripción");
    await user.click(screen.getByRole("button", { name: "Verificar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El perfil expiró");
    expect(screen.getByLabelText("Descripción")).toHaveValue("Mi descripción");
  });

  it("si se cambia de columna con una verificacion en curso, la respuesta vieja no se muestra", async () => {
    const espera = diferido<RespuestaSimulada>();
    api((_m, url) => (url === "/api/verificar" ? espera.promesa : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    await prepararColumna(user);
    await user.type(screen.getByLabelText("Descripción"), "El precio máximo es 5000 dólares.");
    await user.click(screen.getByRole("button", { name: "Verificar" }));
    await user.selectOptions(screen.getByLabelText("Columna"), "canton");
    espera.resolver({ cuerpo: RESPUESTA });
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByText("Con error")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("muestra el resultado con fragmento, regla, features y advertencias", async () => {
    api((_m, url) => (url === "/api/verificar" ? { cuerpo: RESPUESTA } : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    await prepararColumna(user);
    await user.selectOptions(await screen.findByLabelText("Descripciones guardadas"), "d1");
    await user.click(screen.getByRole("button", { name: "Verificar" }));
    expect(await screen.findByText("Con error")).toBeInTheDocument();
    expect(document.querySelector("mark")?.textContent).toBe("5000 dólares");
    expect(screen.getByText("4200")).toBeInTheDocument();
    expect(screen.getByText("unidad no confirmada")).toBeInTheDocument();
    expect(screen.getByText("x_longitud")).toBeInTheDocument();
    expect(screen.getByText(/Unidad no confirmada\./)).toBeInTheDocument();
  });

  it("probabilidad null muestra «no aplica (reglas)», nunca 0", async () => {
    api((_m, url) => (url === "/api/verificar" ? { cuerpo: { ...RESPUESTA, probabilidad: null, umbral: null, verificador: "reglas", features: {} } } : { estado: 404, cuerpo: {} }));
    const user = userEvent.setup();
    await prepararColumna(user);
    await user.type(screen.getByLabelText("Descripción"), "El precio máximo es 5000 dólares.");
    await user.click(screen.getByRole("button", { name: "Verificar" }));
    const prob = await screen.findByText("Probabilidad de con_error");
    expect(prob.nextElementSibling).toHaveTextContent("no aplica (reglas)");
    expect(prob.nextElementSibling).not.toHaveTextContent(/^0/);
  });

  it("una descripcion guardada fixture muestra el banner EJEMPLO DE PRUEBA", async () => {
    api();
    const user = userEvent.setup();
    await prepararColumna(user);
    expect(screen.queryByText(/EJEMPLO DE PRUEBA/)).not.toBeInTheDocument();
    await user.selectOptions(await screen.findByLabelText("Descripciones guardadas"), "d2");
    expect(screen.getByRole("status", { name: "" })).toHaveTextContent("EJEMPLO DE PRUEBA");
  });

  it("todos los controles tienen etiqueta y se recorren con Tab", async () => {
    api();
    const user = userEvent.setup();
    await prepararColumna(user);
    const controles = [...document.querySelectorAll("input, select, textarea, button")];
    for (const c of controles) expect(c, c.outerHTML).toHaveAccessibleName();
    const visitados = new Set<Element>();
    (document.activeElement as HTMLElement | null)?.blur();
    for (let i = 0; i < controles.length + 2; i++) {
      await user.tab();
      if (document.activeElement) visitados.add(document.activeElement);
    }
    // Un grupo de radios entra con Tab por el marcado y se recorre con flechas.
    const alcanzables = controles.filter((x) => !(x as HTMLButtonElement).disabled && !x.matches('input[type=radio]:not(:checked)'));
    for (const c of alcanzables) expect(visitados.has(c), c.outerHTML).toBe(true);
    expect(within(document.body).getByLabelText("Verificador")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Descripción")).toBeInTheDocument());
  });
});
