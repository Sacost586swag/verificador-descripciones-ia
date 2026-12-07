// Espejo de los esquemas de .kiro/specs/05-api-interfaz/design.md. Un cambio en la API exige cambiar este archivo y sus pruebas.
export type Etiqueta = "sin_error" | "con_error";
export type DatosOrigen = "real" | "fixture";
export type Verificador = "mejor" | "arbol_decision" | "random_forest" | "reglas";
export type TipoError = "RANGO_FECHAS" | "UNIDADES" | "VALOR_INEXISTENTE" | "TIPO_COLUMNA" | "CIFRAS";

export interface Salud {
  version: string;
  modelos: Verificador[];
  hay_metricas: boolean;
  generacion_disponible: boolean;
  datos_origen: DatosOrigen;
}

export interface ColumnaResumen {
  clave: string;
  nombre_original: string;
  tipo_logico: string;
  es_codigo: boolean;
  pct_nulos: number;
  n_unicos: number;
}

export interface RespuestaPerfil {
  perfil_id: string;
  n_filas: number;
  n_columnas: number;
  columnas: ColumnaResumen[];
  excluidas: { nombre_original: string; motivo: string }[];
}

export interface TablaCorpus {
  familia_id: string;
  archivo_id: string;
  n_filas: number;
  n_columnas: number;
}

export interface DescripcionGuardada {
  id_descripcion: string;
  modelo_alias: string;
  descripcion: string;
  datos_origen: DatosOrigen;
}

export interface Fragmento {
  texto: string;
  inicio: number;
  fin: number;
}

export interface ResultadoRegla {
  tipo: TipoError;
  regla_id: string;
  activada: boolean;
  evaluable: boolean;
  fragmentos: Fragmento[];
  valor_citado: string | null;
  valor_esperado: string | null;
  explicacion: string;
}

export interface PeticionVerificar {
  perfil_id?: string;
  familia_id?: string;
  columna: string;
  descripcion: string;
  verificador: Verificador;
  unidad?: string;
}

export interface RespuestaVerificar {
  etiqueta: Etiqueta;
  probabilidad: number | null;
  umbral: number | null;
  verificador: string;
  reglas: ResultadoRegla[];
  features: Record<string, number>;
  advertencias: string[];
  datos_origen: DatosOrigen;
}

export interface Progreso {
  hechos: number;
  total: number;
}

export interface ItemAnotacion {
  id_item: string;
  familia_id: string;
  columna: string;
  descripcion: string;
  perfil_verdad: string;
  progreso: Progreso;
}

export type SiguienteAnotacion = ItemAnotacion | { terminado: true; progreso?: Progreso };

// Lista cerrada de lo que la vista Anotar puede mostrar: nunca el modelo generador ni las reglas.
export const CLAVES_ITEM_ANOTACION = ["id_item", "familia_id", "columna", "descripcion", "perfil_verdad", "progreso"] as const;

export interface PeticionAnotacion {
  anotador: string;
  id_item: string;
  err_RANGO_FECHAS: boolean;
  err_UNIDADES: boolean;
  err_VALOR_INEXISTENTE: boolean;
  err_TIPO_COLUMNA: boolean;
  err_CIFRAS: boolean;
  otro_error: boolean;
  fragmento_error: string;
  etiqueta: Etiqueta;
  no_verificable: boolean;
  duda: boolean;
  notas: string;
}

export interface MatrizConfusion {
  etiquetas: ["sin_error", "con_error"];
  absoluta: number[][];
  normalizada: (number | null)[][];
}

export interface MetricasClase {
  precision: number | null;
  recall: number | null;
  f1: number | null;
  soporte: number;
}

export interface MetricasModelo {
  accuracy: number | null;
  por_clase: Record<Etiqueta, MetricasClase>;
  macro: { precision: number | null; recall: number | null; f1: number | null };
  matriz: MatrizConfusion;
  // Anidado como en spec 04 (por_clase.con_error.f1, macro.f1...); se lee con `aplanar`.
  ic95: Record<string, unknown>;
  indefinidas: string[];
}

export interface Metricas {
  meta: { parcial: boolean; generado_utc: string; cobertura_anotacion: number | null };
  test: Record<string, MetricasModelo>;
  // Los campos unknown se estrechan en la vista Resultados con guardas, nunca con `as`.
  comparacion: Record<string, unknown> & { ml_supera_reglas?: boolean; ic_excluye_cero?: boolean };
  tasas_error: Record<string, unknown>;
  reglas_por_tipo: Record<string, unknown>;
  datos_origen: DatosOrigen;
}

export interface RespuestaGenerar {
  descripcion: string;
  modelo_alias: string;
  modelo_id: string;
  fecha_utc: string;
  datos_origen: DatosOrigen;
}
