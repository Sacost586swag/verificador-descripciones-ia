import { esMetricas } from "./guardas";
import type {
  ColumnaResumen,
  DescripcionGuardada,
  Metricas,
  PeticionAnotacion,
  PeticionVerificar,
  Progreso,
  RespuestaGenerar,
  RespuestaPerfil,
  RespuestaVerificar,
  Salud,
  SiguienteAnotacion,
  TablaCorpus,
} from "../tipos/api";

const SIN_API = "No se pudo contactar con la API local";

export class ErrorApi extends Error {
  estado: number;
  constructor(mensaje: string, estado: number) {
    super(mensaje);
    this.name = "ErrorApi";
    this.estado = estado;
  }
}

// FastAPI usa `detail` por defecto; el contrato del plan usa `detalle`. Solo se muestra texto del servidor.
function mensajeDe(cuerpo: unknown): string | null {
  if (typeof cuerpo !== "object" || cuerpo === null) return null;
  for (const clave of ["detalle", "detail"]) {
    const valor = (cuerpo as Record<string, unknown>)[clave];
    if (typeof valor === "string" && valor !== "") return valor;
  }
  return null;
}

async function pedir(ruta: string, init?: RequestInit): Promise<{ estado: number; ok: boolean; cuerpo: unknown }> {
  let respuesta: Response;
  try {
    respuesta = await fetch(ruta, init);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ErrorApi(SIN_API, 0);
  }
  let cuerpo: unknown;
  try {
    cuerpo = await respuesta.json();
  } catch {
    throw new ErrorApi(SIN_API, respuesta.status);
  }
  return { estado: respuesta.status, ok: respuesta.ok, cuerpo };
}

async function pedirOk<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await pedir(ruta, init);
  if (!r.ok) throw new ErrorApi(mensajeDe(r.cuerpo) ?? `La API respondió con el estado ${r.estado}`, r.estado);
  return r.cuerpo as T;
}

const enJson = (cuerpo: unknown, senal?: AbortSignal): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
  signal: senal ?? null,
});

export const obtenerSalud = () => pedirOk<Salud>("/api/salud");

export function subirPerfil(
  archivo: File,
  opciones: { formatoFecha?: string; separadorDecimal?: string; columnaTemporal?: string },
): Promise<RespuestaPerfil> {
  const datos = new FormData();
  datos.append("archivo", archivo);
  if (opciones.formatoFecha) datos.append("formato_fecha", opciones.formatoFecha);
  if (opciones.separadorDecimal) datos.append("separador_decimal", opciones.separadorDecimal);
  if (opciones.columnaTemporal) datos.append("columna_temporal", opciones.columnaTemporal);
  return pedirOk<RespuestaPerfil>("/api/perfil", { method: "POST", body: datos });
}

export const listarCorpus = () => pedirOk<TablaCorpus[]>("/api/corpus");

export const listarColumnas = (perfilId: string) =>
  pedirOk<ColumnaResumen[]>(`/api/perfiles/${encodeURIComponent(perfilId)}/columnas`);

export const listarDescripciones = (familiaId: string, columna: string) =>
  pedirOk<DescripcionGuardada[]>(
    `/api/descripciones?${new URLSearchParams({ familia_id: familiaId, columna })}`,
  );

export const generarDescripcion = (p: { perfil_id?: string; familia_id?: string; columna: string; modelo_alias: string }) =>
  pedirOk<RespuestaGenerar>("/api/descripciones/generar", enJson(p));

export const verificar = (p: PeticionVerificar, senal?: AbortSignal) =>
  pedirOk<RespuestaVerificar>("/api/verificar", enJson(p, senal));

export async function obtenerMetricas(): Promise<{ tipo: "ok"; datos: Metricas } | { tipo: "vacio"; mensaje: string }> {
  const r = await pedir("/api/metricas");
  if (r.estado === 404) return { tipo: "vacio", mensaje: mensajeDe(r.cuerpo) ?? "Aún no hay métricas." };
  if (!r.ok) throw new ErrorApi(mensajeDe(r.cuerpo) ?? `La API respondió con el estado ${r.estado}`, r.estado);
  if (!esMetricas(r.cuerpo)) {
    throw new ErrorApi("metrics.json no tiene el formato esperado; vuelva a ejecutar python -m ia5 evaluate", 0);
  }
  return { tipo: "ok", datos: r.cuerpo as Metricas };
}

export const siguienteAnotacion = (anotador: string) =>
  pedirOk<SiguienteAnotacion>(`/api/anotacion/siguiente?${new URLSearchParams({ anotador })}`);

export const guardarAnotacion = (p: PeticionAnotacion) =>
  pedirOk<{ guardado: true; progreso: Progreso }>("/api/anotacion", enJson(p));

/** Los fallos de red ya son ErrorApi (ver `pedir`); cualquier otra excepcion es un fallo de la interfaz y no se disfraza de red. */
export const aErrorApi = (e: unknown): ErrorApi => {
  if (e instanceof ErrorApi) return e;
  console.error(e);
  return new ErrorApi("Error inesperado en la interfaz; recargue la página.", 0);
};
export const esAborto = (e: unknown): boolean => e instanceof DOMException && e.name === "AbortError";
