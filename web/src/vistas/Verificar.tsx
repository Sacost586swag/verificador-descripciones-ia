import { useEffect, useId, useRef, useState } from "react";
import {
  aErrorApi, ErrorApi, esAborto, generarDescripcion, listarDescripciones, obtenerSalud, verificar,
} from "../api/cliente";
import BannerEjemplo, { useBannerGlobal } from "../componentes/BannerEjemplo";
import EstadoVacio from "../componentes/EstadoVacio";
import { boton, botonSecundario, campo, etiqueta, panel, textoSuave } from "../componentes/estilos";
import FragmentoResaltado from "../componentes/FragmentoResaltado";
import { IconoCheck, IconoCruz } from "../componentes/Iconos";
import MensajeError from "../componentes/MensajeError";
import SelectorTabla, { type SeleccionPerfil } from "../componentes/SelectorTabla";
import TablaFeatures from "../componentes/TablaFeatures";
import { formatoNumero, NOMBRE_TIPO } from "../componentes/textos";
import type { DatosOrigen, DescripcionGuardada, RespuestaVerificar, Salud, Verificador } from "../tipos/api";

const VERIFICADORES: { valor: Verificador; nombre: string }[] = [
  { valor: "mejor", nombre: "Mejor modelo" },
  { valor: "arbol_decision", nombre: "Árbol de decisión" },
  { valor: "random_forest", nombre: "Random forest" },
  { valor: "reglas", nombre: "Solo reglas (línea base)" },
];

interface Resultado { respuesta: RespuestaVerificar; descripcion: string; n: number }

function Veredicto({ r }: { r: RespuestaVerificar }) {
  const con = r.etiqueta === "con_error";
  const sinProb = r.probabilidad === null;
  return (
    <div className={`aparece-veredicto rounded-md border p-4 ${con ? "border-con-error bg-con-error-fondo text-con-error" : "border-sin-error bg-sin-error-fondo text-sin-error"}`}>
      <p className="flex items-center gap-2 font-titulo text-xl font-semibold">
        {con ? <IconoCruz /> : <IconoCheck />}
        {con ? "Con error" : "Sin error"}
      </p>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt>Probabilidad de con_error</dt>
        <dd className="font-semibold">{sinProb ? "no aplica (reglas)" : formatoNumero(r.probabilidad)}</dd>
        <dt>Umbral</dt>
        <dd className="font-semibold">{r.umbral === null ? "no aplica (reglas)" : formatoNumero(r.umbral)}</dd>
        <dt>Verificador</dt>
        <dd className="font-semibold">{r.verificador}</dd>
      </dl>
    </div>
  );
}

function PanelResultado({ r }: { r: Resultado }) {
  const { respuesta } = r;
  const activadas = respuesta.reglas.filter((x) => x.activada);
  const noEvaluables = respuesta.reglas.filter((x) => !x.evaluable);
  const fragmentos = activadas.flatMap((x) => x.fragmentos.map((f) => ({ ...f, tipo: x.tipo })));
  return (
    <div className="space-y-6">
      <Veredicto key={r.n} r={respuesta} />
      <div>
        <h3>Descripción verificada</h3>
        <div className="mt-2 rounded-md border border-linea bg-fondo p-4">
          <FragmentoResaltado descripcion={r.descripcion} fragmentos={fragmentos} />
        </div>
      </div>
      <div>
        <h3>Reglas activadas</h3>
        {activadas.length === 0 ? (
          <p className="mt-2 text-texto-suave">Ninguna regla se activó.</p>
        ) : (
          <ul className="mt-2 space-y-3">
            {activadas.map((x) => (
              <li key={x.regla_id} className="rounded-md border border-linea p-4">
                <p className="font-semibold">{NOMBRE_TIPO[x.tipo]} <code className="font-normal text-texto-suave">{x.regla_id}</code></p>
                <p className="mt-1">
                  Valor citado: <code>{x.valor_citado ?? "—"}</code>. Valor esperado: <code>{x.valor_esperado ?? "—"}</code>.
                </p>
                <p className="mt-1 text-texto-suave">{x.explicacion}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
      {noEvaluables.length > 0 && (
        <div>
          <h3>Reglas no evaluables</h3>
          <ul className="mt-2 list-disc pl-6">
            {noEvaluables.map((x) => (
              <li key={x.regla_id}>{NOMBRE_TIPO[x.tipo]}: {x.explicacion}</li>
            ))}
          </ul>
        </div>
      )}
      {respuesta.advertencias.length > 0 && (
        <div className="rounded-md border border-aviso bg-aviso-fondo p-4 text-aviso">
          <h3>Advertencias</h3>
          <ul className="mt-1 list-disc pl-6">
            {respuesta.advertencias.map((a) => <li key={a}>{a}</li>)}
          </ul>
        </div>
      )}
      <div>
        <h3>Features</h3>
        <div className="mt-2"><TablaFeatures features={respuesta.features} /></div>
      </div>
    </div>
  );
}

export default function Verificar() {
  const id = useId();
  const bannerGlobal = useBannerGlobal();
  const [salud, setSalud] = useState<Salud | null>(null);
  const [errorSalud, setErrorSalud] = useState<ErrorApi | null>(null);
  const [fuente, setFuente] = useState<SeleccionPerfil | null>(null);
  const [columna, setColumna] = useState("");
  const [guardadas, setGuardadas] = useState<DescripcionGuardada[]>([]);
  const [idGuardada, setIdGuardada] = useState("");
  const [errorGuardadas, setErrorGuardadas] = useState<ErrorApi | null>(null);
  const [descripcion, setDescripcion] = useState("");
  const [origenDescripcion, setOrigenDescripcion] = useState<DatosOrigen>("real");
  const [alias, setAlias] = useState("");
  const [generando, setGenerando] = useState(false);
  const [errorGenerar, setErrorGenerar] = useState<ErrorApi | null>(null);
  const [verificador, setVerificador] = useState<Verificador>("mejor");
  const [cargando, setCargando] = useState(false);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [errorVerificar, setErrorVerificar] = useState<ErrorApi | null>(null);
  const control = useRef<AbortController | null>(null);
  const contador = useRef(0);

  useEffect(() => {
    let vigente = true;
    obtenerSalud().then(
      (s) => vigente && setSalud(s),
      (e: unknown) => vigente && setErrorSalud(aErrorApi(e)),
    );
    return () => { vigente = false; };
  }, []);

  useEffect(() => {
    setGuardadas([]);
    setIdGuardada("");
    setErrorGuardadas(null);
    if (!fuente?.familiaId || !columna) return;
    let vigente = true;
    listarDescripciones(fuente.familiaId, columna).then(
      (d) => vigente && setGuardadas(d),
      (e: unknown) => vigente && setErrorGuardadas(aErrorApi(e)),
    );
    return () => { vigente = false; };
  }, [fuente, columna]);

  function cancelarVerificacion() {
    control.current?.abort();
    control.current = null;
    contador.current += 1;
    setCargando(false);
    setResultado(null);
    setErrorVerificar(null);
  }

  function alElegirFuente(s: SeleccionPerfil) {
    cancelarVerificacion();
    setFuente(s);
    setColumna("");
  }

  function alElegirColumna(c: string) {
    cancelarVerificacion();
    setColumna(c);
  }

  function elegirGuardada(idDescripcion: string) {
    const g = guardadas.find((x) => x.id_descripcion === idDescripcion);
    if (!g) return;
    setIdGuardada(idDescripcion);
    setDescripcion(g.descripcion);
    setOrigenDescripcion(g.datos_origen);
    setAlias(g.modelo_alias);
  }

  async function generar() {
    if (!fuente || !columna) return;
    setGenerando(true);
    setErrorGenerar(null);
    try {
      const r = await generarDescripcion({
        ...(fuente.familiaId ? { familia_id: fuente.familiaId } : { perfil_id: fuente.perfilId }),
        columna,
        modelo_alias: alias,
      });
      setDescripcion(r.descripcion);
      setOrigenDescripcion(r.datos_origen);
    } catch (e) {
      setErrorGenerar(aErrorApi(e));
    } finally {
      setGenerando(false);
    }
  }

  async function ejecutar() {
    if (!fuente || !columna) return;
    control.current?.abort();
    const mio = ++contador.current;
    const c = new AbortController();
    control.current = c;
    setCargando(true);
    setErrorVerificar(null);
    setResultado(null);
    const enviada = descripcion;
    try {
      const respuesta = await verificar(
        { ...(fuente.familiaId ? { familia_id: fuente.familiaId } : { perfil_id: fuente.perfilId }), columna, descripcion: enviada, verificador },
        c.signal,
      );
      if (mio === contador.current) setResultado({ respuesta, descripcion: enviada, n: mio });
    } catch (e) {
      if (mio === contador.current && !esAborto(e)) setErrorVerificar(aErrorApi(e));
    } finally {
      if (mio === contador.current) setCargando(false);
    }
  }

  const columnaActual = fuente?.columnas.find((c) => c.clave === columna);
  const generacionOk = salud?.generacion_disponible === true;
  const motivoGenerar = !salud
    ? errorSalud
      ? "No se pudo comprobar si la generación está disponible. Elija una descripción guardada o escriba una."
      : "Comprobando si la generación está disponible…"
    : !generacionOk
      ? "La generación no está disponible: faltan claves o el servicio no responde. Elija una descripción guardada o escriba una."
      : fuente && !fuente.familiaId
        ? "La generación solo opera con tablas del corpus. Con un CSV subido, escriba la descripción."
        : !columna
        ? "Elija una columna para generar."
        : !alias.trim()
          ? "Indique el alias del modelo generador."
          : null;
  const motivoVerificar = !fuente ? "Elija primero una tabla o suba un CSV." : !columna ? "Elija una columna." : !descripcion.trim() ? "Escriba o elija una descripción." : null;
  const hayFixture = origenDescripcion === "fixture" || resultado?.respuesta.datos_origen === "fixture";

  return (
    <>
      {hayFixture && !bannerGlobal && <BannerEjemplo />}
      <div className="grid gap-8 lg:grid-cols-2">
        <div className="space-y-8">
          <section className={panel} aria-labelledby={`${id}-fuente`}>
            <h2 id={`${id}-fuente`} className="mb-4">Fuente y columna</h2>
            <SelectorTabla onPerfil={alElegirFuente} />
            {fuente && (
              <div className="mt-6">
                <label htmlFor={`${id}-columna`} className={etiqueta}>Columna</label>
                <select id={`${id}-columna`} className={campo} value={columna} onChange={(e) => alElegirColumna(e.target.value)}>
                  <option value="" disabled>Elija una columna</option>
                  {fuente.columnas.map((c) => (
                    <option key={c.clave} value={c.clave}>
                      {c.nombre_original} · {c.tipo_logico}{c.es_codigo ? " · código" : ""}
                    </option>
                  ))}
                </select>
                {columnaActual && (
                  <p className={`mt-2 ${textoSuave}`}>
                    Tipo lógico: {columnaActual.tipo_logico}
                    {columnaActual.es_codigo && ". Es un código: sus estadísticos numéricos no son magnitudes"}
                    . Nulos: {formatoNumero(columnaActual.pct_nulos)} %. Valores únicos: {columnaActual.n_unicos.toLocaleString("es")}.
                  </p>
                )}
              </div>
            )}
          </section>

          <section className={panel} aria-labelledby={`${id}-desc`}>
            <h2 id={`${id}-desc`} className="mb-4">Descripción a verificar</h2>
            <div className="space-y-4">
              {fuente?.familiaId && (
                <div>
                  <label htmlFor={`${id}-guardadas`} className={etiqueta}>Descripciones guardadas</label>
                  <select id={`${id}-guardadas`} className={campo} value={idGuardada} onChange={(e) => elegirGuardada(e.target.value)} disabled={guardadas.length === 0}>
                    <option value="" disabled>{guardadas.length === 0 ? "No hay descripciones guardadas para esta columna" : "Elija una descripción guardada"}</option>
                    {guardadas.map((g) => (
                      <option key={g.id_descripcion} value={g.id_descripcion}>{g.modelo_alias}: {g.descripcion.slice(0, 70)}</option>
                    ))}
                  </select>
                  {errorGuardadas && <div className="mt-2"><MensajeError error={errorGuardadas} /></div>}
                </div>
              )}
              <div>
                <label htmlFor={`${id}-texto`} className={etiqueta}>Descripción</label>
                <textarea
                  id={`${id}-texto`} className={`${campo} min-h-[9rem]`} value={descripcion}
                  onChange={(e) => { setDescripcion(e.target.value); setOrigenDescripcion("real"); }}
                />
              </div>
              <div className="grid items-end gap-4 sm:grid-cols-[1fr_auto]">
                <div>
                  <label htmlFor={`${id}-alias`} className={etiqueta}>Modelo generador</label>
                  <input id={`${id}-alias`} className={campo} list={`${id}-aliases`} value={alias} onChange={(e) => setAlias(e.target.value)} />
                  <datalist id={`${id}-aliases`}>
                    {[...new Set(guardadas.map((g) => g.modelo_alias))].map((a) => <option key={a} value={a} />)}
                  </datalist>
                </div>
                <button type="button" className={botonSecundario} onClick={generar} disabled={motivoGenerar !== null || generando} aria-busy={generando} aria-describedby={motivoGenerar ? `${id}-motivo-generar` : undefined}>
                  {generando ? "Generando…" : "Generar"}
                </button>
              </div>
              {motivoGenerar && <p id={`${id}-motivo-generar`} className={textoSuave}>{motivoGenerar}</p>}
              {errorGenerar && <MensajeError error={errorGenerar} />}
            </div>
          </section>

          <section className={panel} aria-labelledby={`${id}-ver`}>
            <h2 id={`${id}-ver`} className="mb-4">Ejecutar verificación</h2>
            <label htmlFor={`${id}-verificador`} className={etiqueta}>Verificador</label>
            <select id={`${id}-verificador`} className={campo} value={verificador} onChange={(e) => setVerificador(e.target.value as Verificador)}>
              {VERIFICADORES.map((v) => {
                const ausente = salud !== null && v.valor !== "reglas" && !salud.modelos.includes(v.valor);
                return <option key={v.valor} value={v.valor} disabled={ausente}>{v.nombre}{ausente ? " (no entrenado)" : ""}</option>;
              })}
            </select>
            <div className="mt-4">
              <button type="button" className={boton} onClick={ejecutar} disabled={motivoVerificar !== null || cargando} aria-busy={cargando} aria-describedby={motivoVerificar ? `${id}-motivo-verificar` : undefined}>
                {cargando ? "Verificando…" : "Verificar"}
              </button>
              {motivoVerificar && <p id={`${id}-motivo-verificar`} className={`mt-2 ${textoSuave}`}>{motivoVerificar}</p>}
            </div>
          </section>
        </div>

        <section className={`${panel} self-start`} aria-labelledby={`${id}-res`} aria-live="polite" aria-busy={cargando}>
          <h2 id={`${id}-res`} className="mb-4">Resultado</h2>
          {errorSalud && <div className="mb-4"><MensajeError error={errorSalud} /></div>}
          {errorVerificar && <MensajeError error={errorVerificar} />}
          {cargando ? (
            <div className="space-y-3" role="status">
              <span className="sr-only">Verificando la descripción…</span>
              <div className="h-16 rounded-md bg-hundido" />
              <div className="h-24 rounded-md bg-hundido" />
              <div className="h-32 rounded-md bg-hundido" />
            </div>
          ) : resultado ? (
            <PanelResultado r={resultado} />
          ) : !errorVerificar ? (
            <EstadoVacio titulo="Sin resultado todavía" mensaje="Elija una tabla y una columna, escriba una descripción y pulse Verificar." />
          ) : null}
        </section>
      </div>
    </>
  );
}
