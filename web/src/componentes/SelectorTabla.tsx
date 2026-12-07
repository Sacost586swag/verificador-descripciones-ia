import { useEffect, useId, useState } from "react";
import { aErrorApi, ErrorApi, listarColumnas, listarCorpus, subirPerfil } from "../api/cliente";
import type { ColumnaResumen, RespuestaPerfil, TablaCorpus } from "../tipos/api";
import { boton, campo, etiqueta, textoSuave } from "./estilos";
import EstadoVacio from "./EstadoVacio";
import MensajeError from "./MensajeError";

export interface SeleccionPerfil {
  perfilId: string;
  familiaId: string | null;
  columnas: ColumnaResumen[];
}

type Fuente = "csv" | "corpus";

export default function SelectorTabla({ onPerfil }: { onPerfil: (s: SeleccionPerfil) => void }) {
  const id = useId();
  const [fuente, setFuente] = useState<Fuente>("corpus");
  const [error, setError] = useState<ErrorApi | null>(null);

  // CSV
  const [archivo, setArchivo] = useState<File | null>(null);
  const [formatoFecha, setFormatoFecha] = useState("");
  const [separador, setSeparador] = useState(",");
  const [subiendo, setSubiendo] = useState(false);
  const [resumen, setResumen] = useState<RespuestaPerfil | null>(null);

  // Corpus
  const [tablas, setTablas] = useState<TablaCorpus[] | null>(null);
  const [cargandoColumnas, setCargandoColumnas] = useState(false);
  const [tablaElegida, setTablaElegida] = useState("");

  useEffect(() => {
    if (fuente !== "corpus" || tablas !== null) return;
    let vigente = true;
    listarCorpus().then(
      (t) => vigente && setTablas(t),
      (e: unknown) => vigente && setError(aErrorApi(e)),
    );
    return () => {
      vigente = false;
    };
  }, [fuente, tablas]);

  async function cargarCsv() {
    if (!archivo) return;
    setSubiendo(true);
    setError(null);
    try {
      const r = await subirPerfil(archivo, {
        ...(formatoFecha ? { formatoFecha } : {}),
        separadorDecimal: separador,
      });
      setResumen(r);
      onPerfil({ perfilId: r.perfil_id, familiaId: null, columnas: r.columnas });
    } catch (e) {
      setError(aErrorApi(e));
    } finally {
      setSubiendo(false);
    }
  }

  async function elegirTabla(familiaId: string) {
    const tabla = tablas?.find((t) => t.familia_id === familiaId);
    if (!tabla) return;
    setTablaElegida(familiaId);
    setCargandoColumnas(true);
    setError(null);
    try {
      // Plan 05, D3: las tablas del corpus usan perfil_id = corpus:<familia_id>:<archivo_id>.
      const perfilId = `corpus:${tabla.familia_id}:${tabla.archivo_id}`;
      onPerfil({ perfilId, familiaId: tabla.familia_id, columnas: await listarColumnas(perfilId) });
    } catch (e) {
      setError(aErrorApi(e));
    } finally {
      setCargandoColumnas(false);
    }
  }

  return (
    <div className="space-y-4">
      <fieldset className="flex flex-wrap gap-2">
        <legend className={etiqueta}>Fuente de los datos</legend>
        {(["corpus", "csv"] as const).map((f) => (
          <label
            key={f}
            className={`flex min-h-[44px] cursor-pointer items-center gap-2 rounded-md border px-4 py-2 font-semibold ${
              fuente === f ? "border-acento bg-acento-suave text-acento" : "border-borde bg-superficie text-texto"
            }`}
          >
            <input type="radio" name={`${id}-fuente`} checked={fuente === f} onChange={() => { setFuente(f); setError(null); }} />
            {f === "csv" ? "Subir CSV" : "Tabla del corpus"}
          </label>
        ))}
      </fieldset>

      {fuente === "csv" ? (
        <div className="space-y-4">
          <div>
            <label htmlFor={`${id}-archivo`} className={etiqueta}>Archivo CSV</label>
            <input id={`${id}-archivo`} type="file" accept=".csv,text/csv" className={campo} onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
            <p className={`mt-1 ${textoSuave}`}>El archivo vive solo en memoria de la API local; no se guarda ni se envía a ningún modelo externo.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor={`${id}-fecha`} className={etiqueta}>Formato de fecha</label>
              <input id={`${id}-fecha`} className={campo} value={formatoFecha} placeholder="DD/MM/AAAA (por defecto)" onChange={(e) => setFormatoFecha(e.target.value)} />
            </div>
            <div>
              <label htmlFor={`${id}-decimal`} className={etiqueta}>Separador decimal</label>
              <select id={`${id}-decimal`} className={campo} value={separador} onChange={(e) => setSeparador(e.target.value)}>
                <option value=",">Coma (1234,50)</option>
                <option value=".">Punto (1234.50)</option>
              </select>
            </div>
          </div>
          <button type="button" className={boton} onClick={cargarCsv} disabled={!archivo || subiendo} aria-busy={subiendo}>
            {subiendo ? "Cargando archivo…" : "Cargar archivo"}
          </button>
          {resumen && (
            <div aria-live="polite" className="rounded-md border border-linea bg-hundido p-4">
              <p>
                {resumen.n_filas.toLocaleString("es")} filas y {resumen.n_columnas} columnas.
              </p>
              {resumen.excluidas.length > 0 && (
                <>
                  <p className="mt-2 font-semibold">Columnas excluidas por privacidad</p>
                  <ul className="list-disc pl-6">
                    {resumen.excluidas.map((c) => (
                      <li key={c.nombre_original}><code>{c.nombre_original}</code>: {c.motivo}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
        </div>
      ) : tablas === null ? (
        error ? null : <p className={textoSuave} role="status">Cargando tablas del corpus…</p>
      ) : tablas.length === 0 ? (
        <EstadoVacio titulo="El corpus está vacío" mensaje="No hay perfiles en data/profiles/. Genérelos con el comando indicado o suba un CSV." comando="python -m ia5 profile" />
      ) : (
        <div>
          <label htmlFor={`${id}-tabla`} className={etiqueta}>Tabla</label>
          <select id={`${id}-tabla`} className={campo} value={tablaElegida} onChange={(e) => void elegirTabla(e.target.value)} disabled={cargandoColumnas} aria-busy={cargandoColumnas}>
            <option value="" disabled>Elija una tabla</option>
            {tablas.map((t) => (
              <option key={t.familia_id} value={t.familia_id}>
                {t.familia_id} ({t.n_columnas} columnas)
              </option>
            ))}
          </select>
        </div>
      )}

      {error && <MensajeError error={error} />}
    </div>
  );
}
