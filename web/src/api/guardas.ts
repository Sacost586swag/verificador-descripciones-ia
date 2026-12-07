// Estrechan con guardas las secciones de metrics.json cuyo detalle no fija el contrato (nunca con `as`).
import { formatoNumero } from "../componentes/textos";

export const esObjeto = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
export const esNumero = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
export const esIntervalo = (v: unknown): v is [number, number] => Array.isArray(v) && v.length === 2 && esNumero(v[0]) && esNumero(v[1]);

export const textoIntervalo = (ic: [number, number] | null) =>
  ic === null ? "indefinida" : `[${formatoNumero(ic[0])}; ${formatoNumero(ic[1])}]`;

/** Valor primitivo, intervalo o null en texto. Lo demas no es un valor: devuelve null. */
export function textoValor(v: unknown): string | null {
  if (v === null) return "indefinida";
  if (esNumero(v)) return formatoNumero(v);
  if (typeof v === "boolean") return v ? "Sí" : "No";
  if (typeof v === "string") return v;
  if (esIntervalo(v)) return textoIntervalo(v);
  return null;
}

/** Aplana un objeto anidado en pares clave -> texto (la clave conserva la ruta). */
export function aplanar(v: unknown, ruta = ""): { clave: string; texto: string }[] {
  const texto = textoValor(v);
  if (texto !== null) return ruta ? [{ clave: ruta, texto }] : [];
  if (!esObjeto(v)) return [];
  return Object.entries(v).flatMap(([k, hijo]) => aplanar(hijo, ruta ? `${ruta} / ${k}` : k));
}

const esFila = (v: unknown) => Array.isArray(v) && v.length === 2;
const esMatriz = (v: unknown): boolean =>
  esObjeto(v) &&
  Array.isArray(v["etiquetas"]) && v["etiquetas"].length === 2 &&
  Array.isArray(v["absoluta"]) && v["absoluta"].length === 2 && v["absoluta"].every((f) => esFila(f) && f.every(esNumero)) &&
  Array.isArray(v["normalizada"]) && v["normalizada"].length === 2 && v["normalizada"].every((f) => esFila(f) && f.every((x: unknown) => x === null || esNumero(x)));
const esClase = (v: unknown) => esObjeto(v) && esNumero(v["soporte"]);
const esModelo = (v: unknown): boolean =>
  esObjeto(v) && esObjeto(v["por_clase"]) && esClase(v["por_clase"]["sin_error"]) && esClase(v["por_clase"]["con_error"]) &&
  esObjeto(v["macro"]) && esMatriz(v["matriz"]) && esObjeto(v["ic95"]) && Array.isArray(v["indefinidas"]);

/** Valida el nucleo de metrics.json que las vistas indexan sin comprobar. Lo demas se lee con guardas. */
export function esMetricas(v: unknown): boolean {
  return (
    esObjeto(v) &&
    esObjeto(v["meta"]) && typeof v["meta"]["parcial"] === "boolean" && typeof v["meta"]["generado_utc"] === "string" &&
    esObjeto(v["test"]) && Object.values(v["test"]).every(esModelo) &&
    esObjeto(v["comparacion"]) && esObjeto(v["tasas_error"]) && esObjeto(v["reglas_por_tipo"]) &&
    typeof v["datos_origen"] === "string"
  );
}

export interface Barra { etiqueta: string; valor: number; ic: [number, number] | null }

/** Busca tasas: un numero, o un objeto con `tasa`/`valor`/`media` y su `ic95`/`ic`. */
export function aBarras(v: unknown, ruta = ""): Barra[] {
  if (esNumero(v)) return [{ etiqueta: ruta, valor: v, ic: null }];
  if (!esObjeto(v)) return [];
  const valor = [v["tasa"], v["valor"], v["media"]].find(esNumero);
  if (valor !== undefined) {
    const ic = [v["ic95"], v["ic"]].find(esIntervalo) ?? null;
    return [{ etiqueta: ruta, valor, ic }];
  }
  return Object.entries(v).flatMap(([k, hijo]) => aBarras(hijo, ruta ? `${ruta} · ${k}` : k));
}

export interface FilaRegla { clave: string; precision: number | null; recall: number | null; soporte: number | null }

const numeroONulo = (v: unknown) => (esNumero(v) ? v : null);

/** Filas con precision, recall o soporte, por tipo y por regla_id. */
export function aFilasReglas(v: unknown, ruta = ""): FilaRegla[] {
  if (!esObjeto(v)) return [];
  if (["precision", "recall", "soporte"].some((k) => k in v && (v[k] === null || esNumero(v[k])))) {
    return [{ clave: ruta, precision: numeroONulo(v["precision"]), recall: numeroONulo(v["recall"]), soporte: numeroONulo(v["soporte"]) }];
  }
  return Object.entries(v).flatMap(([k, hijo]) => aFilasReglas(hijo, ruta ? `${ruta} · ${k}` : k));
}
