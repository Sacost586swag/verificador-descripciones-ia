import type { TipoError } from "../tipos/api";

export const TIPOS_ERROR: readonly TipoError[] = ["RANGO_FECHAS", "UNIDADES", "VALOR_INEXISTENTE", "TIPO_COLUMNA", "CIFRAS"];

export const NOMBRE_TIPO: Record<TipoError, string> = {
  RANGO_FECHAS: "Rango de fechas",
  UNIDADES: "Unidades",
  VALOR_INEXISTENTE: "Valor inexistente",
  TIPO_COLUMNA: "Tipo de columna",
  CIFRAS: "Cifras",
};

const numero = new Intl.NumberFormat("es", { maximumFractionDigits: 4 });
/** Numero con coma decimal; `null` nunca se convierte en 0. */
export const formatoNumero = (n: number | null, vacio = "—") => (n === null ? vacio : numero.format(n));
