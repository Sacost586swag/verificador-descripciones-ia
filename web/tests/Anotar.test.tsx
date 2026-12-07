import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FormularioAnotacion, { derivarEtiqueta } from "../src/componentes/FormularioAnotacion";
import Anotar from "../src/vistas/Anotar";
import { CLAVES_ITEM_ANOTACION, type ItemAnotacion } from "../src/tipos/api";
import { simularApi } from "./ayudas";

const ITEM: ItemAnotacion = {
  id_item: "it-1", familia_id: "fam1", columna: "PRECIO", descripcion: "El precio máximo es 5000 dólares.",
  perfil_verdad: "max=4200\nmin=100", progreso: { hechos: 3, total: 10 },
};
const SIN_ERR = { RANGO_FECHAS: false, UNIDADES: false, VALOR_INEXISTENTE: false, TIPO_COLUMNA: false, CIFRAS: false };

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("derivarEtiqueta", () => {
  it("es con_error si hay alguna casilla marcada", () => {
    expect(derivarEtiqueta({ err: SIN_ERR, otro_error: false })).toBe("sin_error");
    expect(derivarEtiqueta({ err: { ...SIN_ERR, CIFRAS: true }, otro_error: false })).toBe("con_error");
    expect(derivarEtiqueta({ err: SIN_ERR, otro_error: true })).toBe("con_error");
  });
});

describe("FormularioAnotacion", () => {
  it("marcar un tipo cambia la etiqueta, desmarcar la devuelve, y no es editable", async () => {
    const user = userEvent.setup();
    render(<FormularioAnotacion item={ITEM} anotador="ana" onGuardado={() => {}} />);
    const etiqueta = screen.getByRole("status", { name: "Etiqueta derivada" });
    expect(etiqueta).toHaveTextContent("sin_error");
    await user.click(screen.getByRole("checkbox", { name: "Unidades" }));
    expect(etiqueta).toHaveTextContent("con_error");
    await user.click(screen.getByRole("checkbox", { name: "Unidades" }));
    expect(etiqueta).toHaveTextContent("sin_error");
    expect(screen.queryByRole("textbox", { name: /Etiqueta/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /Etiqueta/ })).not.toBeInTheDocument();
  });

  it("422 al guardar muestra el campo en conflicto y conserva lo marcado", async () => {
    simularApi(() => ({ estado: 422, cuerpo: { detalle: "Incoherencia en el campo etiqueta: hay errores marcados." } }));
    const user = userEvent.setup();
    render(<FormularioAnotacion item={ITEM} anotador="ana" onGuardado={() => {}} />);
    await user.click(screen.getByRole("checkbox", { name: "Cifras" }));
    await user.type(screen.getByLabelText("Fragmento con error"), "5000 dólares");
    await user.click(screen.getByRole("button", { name: "Guardar y siguiente" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("campo etiqueta");
    expect(screen.getByRole("checkbox", { name: "Cifras" })).toBeChecked();
    expect(screen.getByLabelText("Fragmento con error")).toHaveValue("5000 dólares");
  });

  it("envia solo los campos del formulario, el id del item y la etiqueta derivada", async () => {
    const f = simularApi(() => ({ cuerpo: { guardado: true, progreso: { hechos: 4, total: 10 } } }));
    const alGuardar = vi.fn();
    const user = userEvent.setup();
    render(<FormularioAnotacion item={ITEM} anotador="ana" onGuardado={alGuardar} />);
    await user.click(screen.getByRole("checkbox", { name: "Cifras" }));
    await user.click(screen.getByRole("button", { name: "Guardar y siguiente" }));
    await screen.findByRole("button", { name: "Guardar y siguiente" });
    const cuerpo = JSON.parse(String((f.mock.calls[0]?.[1] as RequestInit).body)) as Record<string, unknown>;
    expect(cuerpo).toMatchObject({ anotador: "ana", id_item: "it-1", err_CIFRAS: true, err_UNIDADES: false, etiqueta: "con_error", duda: false });
    expect(alGuardar).toHaveBeenCalledWith({ hechos: 4, total: 10 });
  });
});

describe("Anotar", () => {
  it("no muestra claves extra como modelo_alias o reglas aunque la API las enviara", async () => {
    localStorage.setItem("ia5_anotador", "ana");
    simularApi(() => ({ cuerpo: { ...ITEM, modelo_alias: "MODELO_SECRETO", reglas: [{ regla_id: "REGLA_SECRETA" }], condicion: "CONDICION_SECRETA" } }));
    const { container } = render(<Anotar />);
    expect(await screen.findByText("El precio máximo es 5000 dólares.")).toBeInTheDocument();
    for (const oculto of ["MODELO_SECRETO", "REGLA_SECRETA", "CONDICION_SECRETA", "modelo_alias"]) {
      expect(container.textContent).not.toContain(oculto);
    }
    expect(screen.getByText(/max=4200/)).toBeInTheDocument();
    const barra = screen.getByRole("progressbar", { name: "Progreso de anotación" });
    expect(barra).toHaveAttribute("aria-valuenow", "3");
    expect(barra).toHaveAttribute("aria-valuemax", "10");
    expect(CLAVES_ITEM_ANOTACION).toContain("perfil_verdad");
  });

  it("valida el nombre del anotador y lo guarda solo como nombre", async () => {
    const f = simularApi(() => ({ cuerpo: ITEM }));
    const user = userEvent.setup();
    render(<Anotar />);
    await user.type(screen.getByLabelText("Anotador"), "Ana Pérez");
    await user.click(screen.getByRole("button", { name: "Empezar a anotar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("minúsculas");
    expect(f).not.toHaveBeenCalled();
    await user.clear(screen.getByLabelText("Anotador"));
    await user.type(screen.getByLabelText("Anotador"), "ana_01");
    await user.click(screen.getByRole("button", { name: "Empezar a anotar" }));
    expect(await screen.findByText("El precio máximo es 5000 dólares.")).toBeInTheDocument();
    expect(localStorage.getItem("ia5_anotador")).toBe("ana_01");
    expect(localStorage.length).toBe(1);
  });

  it("terminado muestra el estado final con el progreso", async () => {
    localStorage.setItem("ia5_anotador", "ana");
    simularApi(() => ({ cuerpo: { terminado: true, progreso: { hechos: 10, total: 10 } } }));
    render(<Anotar />);
    expect(await screen.findByText("No quedan ítems por anotar")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "10");
  });

  it("terminado sin progreso (como en design.md) no rompe", async () => {
    localStorage.setItem("ia5_anotador", "ana");
    simularApi(() => ({ cuerpo: { terminado: true } }));
    render(<Anotar />);
    expect(await screen.findByText("No quedan ítems por anotar")).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("sin hoja (404) muestra el mensaje del servidor", async () => {
    localStorage.setItem("ia5_anotador", "ana");
    simularApi(() => ({ estado: 404, cuerpo: { detalle: "No existe la hoja. Ejecute python -m ia5 annotation-sheet" } }));
    render(<Anotar />);
    expect(await screen.findByRole("alert")).toHaveTextContent("annotation-sheet");
  });
});
