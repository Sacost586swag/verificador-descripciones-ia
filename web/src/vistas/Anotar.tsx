import { useEffect, useId, useState } from "react";
import { aErrorApi, ErrorApi, siguienteAnotacion } from "../api/cliente";
import EstadoVacio from "../componentes/EstadoVacio";
import { boton, campo, etiqueta, panel, textoSuave } from "../componentes/estilos";
import FormularioAnotacion from "../componentes/FormularioAnotacion";
import MensajeError from "../componentes/MensajeError";
import type { Progreso, SiguienteAnotacion } from "../tipos/api";

const CLAVE_ALMACEN = "ia5_anotador";
const PATRON = /^[a-z0-9_]{1,40}$/;

function Barra({ progreso }: { progreso: Progreso }) {
  const porcentaje = progreso.total > 0 ? (progreso.hechos / progreso.total) * 100 : 0;
  return (
    <div>
      <div role="progressbar" aria-label="Progreso de anotación" aria-valuemin={0} aria-valuemax={progreso.total} aria-valuenow={progreso.hechos} className="h-3 w-full overflow-hidden rounded-full border border-borde bg-hundido">
        <div className="h-full bg-acento" style={{ width: `${porcentaje}%` }} />
      </div>
      <p className={`mt-1 ${textoSuave}`}>{progreso.hechos} de {progreso.total} ítems anotados</p>
    </div>
  );
}

export default function Anotar() {
  const id = useId();
  const [nombre, setNombre] = useState(() => localStorage.getItem(CLAVE_ALMACEN) ?? "");
  const [activo, setActivo] = useState(() => (PATRON.test(localStorage.getItem(CLAVE_ALMACEN) ?? "") ? (localStorage.getItem(CLAVE_ALMACEN) ?? "") : ""));
  const [errorNombre, setErrorNombre] = useState<string | null>(null);
  const [siguiente, setSiguiente] = useState<SiguienteAnotacion | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const [cargando, setCargando] = useState(false);
  const [ronda, setRonda] = useState(0);

  useEffect(() => {
    if (!activo) return;
    let vigente = true;
    setCargando(true);
    setError(null);
    siguienteAnotacion(activo).then(
      (r) => vigente && setSiguiente(r),
      (e: unknown) => vigente && setError(aErrorApi(e)),
    ).finally(() => vigente && setCargando(false));
    return () => { vigente = false; };
  }, [activo, ronda]);

  function empezar(e: React.FormEvent) {
    e.preventDefault();
    if (!PATRON.test(nombre)) {
      setErrorNombre("Use solo minúsculas sin tilde, números y guion bajo, de 1 a 40 caracteres (por ejemplo ana_01).");
      return;
    }
    setErrorNombre(null);
    localStorage.setItem(CLAVE_ALMACEN, nombre); // solo el nombre, como comodidad
    setSiguiente(null);
    setActivo(nombre);
    setRonda((r) => r + 1);
  }

  return (
    <div className="space-y-8">
      <form onSubmit={empezar} className={`${panel} grid items-start gap-4 sm:grid-cols-[1fr_auto]`} noValidate>
        <div>
          <label htmlFor={`${id}-anotador`} className={etiqueta}>Anotador</label>
          <input id={`${id}-anotador`} className={campo} value={nombre} onChange={(e) => setNombre(e.target.value)} aria-invalid={errorNombre !== null} aria-describedby={`${id}-ayuda`} autoComplete="off" />
          <p id={`${id}-ayuda`} className={`mt-1 ${textoSuave}`}>Su identificador, sin cuenta ni contraseña. Cada anotador tiene su propia hoja.</p>
          {errorNombre && <p role="alert" className="mt-2 text-con-error">{errorNombre}</p>}
        </div>
        <button type="submit" className={`${boton} sm:mt-7`}>Empezar a anotar</button>
      </form>

      {error && <MensajeError error={error} />}
      {cargando && !siguiente && (
        <div role="status" className="space-y-3">
          <span className="sr-only">Cargando el siguiente ítem…</span>
          <div className="h-24 rounded-lg bg-hundido" />
          <div className="h-48 rounded-lg bg-hundido" />
        </div>
      )}

      {siguiente && "terminado" in siguiente ? (
        <div className="space-y-4">
          <EstadoVacio titulo="No quedan ítems por anotar" mensaje="Ha terminado su hoja. Gracias." />
          {siguiente.progreso && <Barra progreso={siguiente.progreso} />}
        </div>
      ) : siguiente ? (
        <div className="grid gap-8 lg:grid-cols-2">
          <section className={`${panel} space-y-4 self-start`} aria-labelledby={`${id}-item`}>
            <h2 id={`${id}-item`}>Ítem a anotar</h2>
            <Barra progreso={siguiente.progreso} />
            <dl className="space-y-3">
              <div><dt className="text-sm font-semibold text-texto-suave">Tabla</dt><dd><code>{siguiente.familia_id}</code></dd></div>
              <div><dt className="text-sm font-semibold text-texto-suave">Columna</dt><dd><code>{siguiente.columna}</code></dd></div>
              <div><dt className="text-sm font-semibold text-texto-suave">Descripción</dt><dd className="whitespace-pre-wrap">{siguiente.descripcion}</dd></div>
              <div><dt className="text-sm font-semibold text-texto-suave">Perfil de verdad</dt><dd><pre className="dato overflow-x-auto whitespace-pre-wrap rounded-md border border-linea bg-fondo p-3">{siguiente.perfil_verdad}</pre></dd></div>
            </dl>
          </section>
          <section className={panel} aria-labelledby={`${id}-form`}>
            <h2 id={`${id}-form`} className="mb-4">Su anotación</h2>
            <FormularioAnotacion key={siguiente.id_item} item={siguiente} anotador={activo} onGuardado={() => setRonda((r) => r + 1)} />
          </section>
        </div>
      ) : null}
    </div>
  );
}
