import { useEffect, useId, useState } from "react";
import { aErrorApi, ErrorApi, obtenerMetricas } from "../api/cliente";
import { aBarras, aFilasReglas, aplanar, textoValor } from "../api/guardas";
import BannerEjemplo, { useBannerGlobal } from "../componentes/BannerEjemplo";
import BarrasTasa from "../componentes/BarrasTasa";
import EstadoVacio from "../componentes/EstadoVacio";
import { botonSecundario, campo, etiqueta, panel, textoSuave } from "../componentes/estilos";
import MatrizConfusion from "../componentes/MatrizConfusion";
import MensajeError from "../componentes/MensajeError";
import TablaMetricas from "../componentes/TablaMetricas";
import { formatoNumero } from "../componentes/textos";
import type { Metricas } from "../tipos/api";

type Estado =
  | { tipo: "cargando" }
  | { tipo: "vacio"; mensaje: string }
  | { tipo: "error"; error: ErrorApi }
  | { tipo: "ok"; datos: Metricas };

type ModoMatriz = "absoluta" | "normalizada";

const nombreClave = (k: string) => k.replaceAll("_", " ");

export default function Resultados() {
  const id = useId();
  const bannerGlobal = useBannerGlobal();
  const [estado, setEstado] = useState<Estado>({ tipo: "cargando" });
  const [modelo, setModelo] = useState("");
  const [modo, setModo] = useState<ModoMatriz>("absoluta");

  useEffect(() => {
    let vigente = true;
    obtenerMetricas().then(
      (r) => {
        if (!vigente) return;
        if (r.tipo === "vacio") return setEstado({ tipo: "vacio", mensaje: r.mensaje });
        setEstado({ tipo: "ok", datos: r.datos });
        setModelo((previo) => previo || (Object.keys(r.datos.test).find((k) => k !== "mayoritaria" && k !== "reglas") ?? Object.keys(r.datos.test)[0] ?? ""));
      },
      (e: unknown) => vigente && setEstado({ tipo: "error", error: aErrorApi(e) }),
    );
    return () => { vigente = false; };
  }, []);

  if (estado.tipo === "cargando") {
    return (
      <div role="status" className="space-y-4">
        <span className="sr-only">Cargando métricas…</span>
        <div className="h-10 w-64 rounded-md bg-hundido" />
        <div className="h-64 rounded-lg bg-hundido" />
      </div>
    );
  }
  if (estado.tipo === "error") return <MensajeError error={estado.error} />;
  if (estado.tipo === "vacio") {
    return <EstadoVacio titulo="Aún no hay métricas" mensaje={estado.mensaje} comando="python -m ia5 evaluate" />;
  }

  const { datos } = estado;
  // Fail-closed: solo `real` se muestra; fixture o cualquier otro valor se bloquea.
  if (datos.datos_origen !== "real") {
    return (
      <>
        {!bannerGlobal && <BannerEjemplo />}
        <EstadoVacio titulo="Las métricas son de prueba y no se muestran" mensaje="La vista Resultados solo presenta métricas reales calculadas con el comando del repositorio. Genere las reales y recargue." comando="python -m ia5 evaluate" />
      </>
    );
  }
  const actual = datos.test[modelo];
  const comparacion = datos.comparacion;
  const resto = aplanar(Object.fromEntries(Object.entries(comparacion).filter(([k]) => k !== "ml_supera_reglas" && k !== "ic_excluye_cero")));
  const indicador = (v: boolean | undefined) => (v === undefined ? "no disponible" : v ? "Sí" : "No");
  const grupos = Object.entries(datos.tasas_error).map(([clave, v]) => ({ clave, barras: aBarras(v) })).filter((g) => g.barras.length > 0);
  const filasReglas = aFilasReglas(datos.reglas_por_tipo);
  const intervalos = actual ? aplanar(actual.ic95) : [];

  return (
    <div className="space-y-8">
      {datos.meta.parcial && (
        <p role="note" className="rounded-md border border-aviso bg-aviso-fondo p-4 text-aviso">
          Resultados parciales: la anotación no está completa, no los use como resultado final.
        </p>
      )}
      <p className={textoSuave}>
        Generado: {datos.meta.generado_utc}.
        {datos.meta.cobertura_anotacion !== null && <> Cobertura de anotación: {formatoNumero(datos.meta.cobertura_anotacion)}.</>}
      </p>

      <section className={panel} aria-labelledby={`${id}-matriz`}>
        <h2 id={`${id}-matriz`} className="mb-4">Matriz de confusión</h2>
        <div className="mb-6 flex flex-wrap items-end gap-6">
          <div className="min-w-[14rem]">
            <label htmlFor={`${id}-modelo`} className={etiqueta}>Modelo</label>
            <select id={`${id}-modelo`} className={campo} value={modelo} onChange={(e) => setModelo(e.target.value)}>
              {Object.keys(datos.test).map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
          <fieldset className="flex gap-2 lg:hidden">
            <legend className={etiqueta}>Mostrar matriz</legend>
            {(["absoluta", "normalizada"] as const).map((m) => (
              <label key={m} className={`${botonSecundario} cursor-pointer ${modo === m ? "bg-acento-suave text-acento" : ""}`}>
                <input type="radio" name={`${id}-modo`} checked={modo === m} onChange={() => setModo(m)} />
                {m === "absoluta" ? "Absoluta" : "Normalizada"}
              </label>
            ))}
          </fieldset>
        </div>
        {actual ? (
          <div className="grid gap-8 lg:grid-cols-2">
            <div className={modo === "absoluta" ? "" : "hidden lg:block"}><MatrizConfusion matriz={actual.matriz} modo="absoluta" titulo={modelo} /></div>
            <div className={modo === "normalizada" ? "" : "hidden lg:block"}><MatrizConfusion matriz={actual.matriz} modo="normalizada" titulo={modelo} /></div>
          </div>
        ) : (
          <p className="text-texto-suave">Este modelo no tiene matriz en las métricas.</p>
        )}
        {actual && actual.indefinidas.length > 0 && (
          <p className={`mt-4 ${textoSuave}`}>Métricas indefinidas (división por cero): {actual.indefinidas.join(", ")}.</p>
        )}
      </section>

      <section className={panel} aria-labelledby={`${id}-metricas`}>
        <h2 id={`${id}-metricas`} className="mb-4">Métricas por clase y macro</h2>
        <TablaMetricas modelos={datos.test} />
        {intervalos.length > 0 && (
          <div className="mt-6">
            <h3>Intervalos del 95 % de <code>{modelo}</code></h3>
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
              {intervalos.map((f) => (
                <div key={f.clave} className="contents">
                  <dt><code>{f.clave}</code></dt>
                  <dd>{f.texto}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
      </section>

      <section className={panel} aria-labelledby={`${id}-comparacion`}>
        <h2 id={`${id}-comparacion`} className="mb-4">Comparación con las líneas base</h2>
        <p className={`mb-4 ${textoSuave}`}>La clase mayoritaria y el verificador de reglas están en la tabla de métricas. Si el aprendizaje automático no supera a las reglas, se reporta así.</p>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
          <dt><code>ml_supera_reglas</code></dt>
          <dd className="font-semibold">{indicador(comparacion.ml_supera_reglas)}</dd>
          <dt><code>ic_excluye_cero</code></dt>
          <dd className="font-semibold">{indicador(comparacion.ic_excluye_cero)}</dd>
          {resto.map((f) => (
            <div key={f.clave} className="contents">
              <dt>{nombreClave(f.clave)}</dt>
              <dd>{f.texto}</dd>
            </div>
          ))}
        </dl>
      </section>

      {grupos.length > 0 && (
        <section className={panel} aria-labelledby={`${id}-tasas`}>
          <h2 id={`${id}-tasas`} className="mb-4">Tasas de error por modelo y por tipo</h2>
          <div className="space-y-8">
            {grupos.map((g) => <BarrasTasa key={g.clave} titulo={nombreClave(g.clave)} datos={g.barras} />)}
          </div>
        </section>
      )}

      {filasReglas.length > 0 && (
        <section className={panel} aria-labelledby={`${id}-reglas`}>
          <h2 id={`${id}-reglas`} className="mb-4">Precisión y recall de las reglas por tipo</h2>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Reglas por tipo">
            <table className="w-full min-w-[32rem] border-collapse text-right">
              <caption className="sr-only">Precisión, recall y soporte de las reglas por tipo de error</caption>
              <thead>
                <tr className="border-b border-borde">
                  <th scope="col" className="py-2 pr-4 text-left text-sm">Tipo o regla</th>
                  <th scope="col" className="px-2 py-2 text-sm">Precisión</th>
                  <th scope="col" className="px-2 py-2 text-sm">Recall</th>
                  <th scope="col" className="px-2 py-2 text-sm">Soporte</th>
                </tr>
              </thead>
              <tbody>
                {filasReglas.map((f) => (
                  <tr key={f.clave} className="border-b border-linea">
                    <th scope="row" className="py-2 pr-4 text-left font-normal"><code>{f.clave}</code></th>
                    <td className="px-2 py-2">{textoValor(f.precision)}</td>
                    <td className="px-2 py-2">{textoValor(f.recall)}</td>
                    <td className="px-2 py-2">{textoValor(f.soporte)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
