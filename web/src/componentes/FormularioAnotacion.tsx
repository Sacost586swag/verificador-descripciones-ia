import { useId, useState } from "react";
import { aErrorApi, ErrorApi, guardarAnotacion } from "../api/cliente";
import type { Etiqueta, ItemAnotacion, Progreso, TipoError } from "../tipos/api";
import { boton, campo, etiqueta as claseEtiqueta, textoSuave } from "./estilos";
import { IconoCheck, IconoCruz } from "./Iconos";
import MensajeError from "./MensajeError";
import { NOMBRE_TIPO, TIPOS_ERROR } from "./textos";

export function derivarEtiqueta(c: { err: Record<TipoError, boolean>; otro_error: boolean }): Etiqueta {
  return c.otro_error || TIPOS_ERROR.some((t) => c.err[t]) ? "con_error" : "sin_error";
}

const SIN_ERRORES = Object.fromEntries(TIPOS_ERROR.map((t) => [t, false])) as Record<TipoError, boolean>;

function Casilla({ etiqueta, marcada, onCambio }: { etiqueta: string; marcada: boolean; onCambio: (v: boolean) => void }) {
  return (
    <label className="flex min-h-[44px] cursor-pointer items-center gap-3">
      <input type="checkbox" className="h-5 w-5" checked={marcada} onChange={(e) => onCambio(e.target.checked)} />
      {etiqueta}
    </label>
  );
}

export default function FormularioAnotacion({ item, anotador, onGuardado }: { item: ItemAnotacion; anotador: string; onGuardado: (p: Progreso) => void }) {
  const id = useId();
  const [err, setErr] = useState(SIN_ERRORES);
  const [otroError, setOtroError] = useState(false);
  const [fragmento, setFragmento] = useState("");
  const [noVerificable, setNoVerificable] = useState(false);
  const [duda, setDuda] = useState(false);
  const [notas, setNotas] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<ErrorApi | null>(null);
  const etiqueta = derivarEtiqueta({ err, otro_error: otroError });
  const con = etiqueta === "con_error";

  async function guardar(e: React.FormEvent) {
    e.preventDefault();
    setGuardando(true);
    setError(null);
    try {
      const r = await guardarAnotacion({
        anotador,
        id_item: item.id_item,
        err_RANGO_FECHAS: err.RANGO_FECHAS,
        err_UNIDADES: err.UNIDADES,
        err_VALOR_INEXISTENTE: err.VALOR_INEXISTENTE,
        err_TIPO_COLUMNA: err.TIPO_COLUMNA,
        err_CIFRAS: err.CIFRAS,
        otro_error: otroError,
        fragmento_error: fragmento,
        etiqueta,
        no_verificable: noVerificable,
        duda,
        notas,
      });
      onGuardado(r.progreso);
    } catch (e2) {
      setError(aErrorApi(e2));
    } finally {
      setGuardando(false);
    }
  }

  return (
    <form onSubmit={guardar} className="space-y-6">
      <fieldset>
        <legend className={claseEtiqueta}>Tipos de error presentes</legend>
        {TIPOS_ERROR.map((t) => (
          <Casilla key={t} etiqueta={NOMBRE_TIPO[t]} marcada={err[t]} onCambio={(v) => setErr({ ...err, [t]: v })} />
        ))}
        <Casilla etiqueta="Otro error" marcada={otroError} onCambio={setOtroError} />
      </fieldset>

      <div>
        <label htmlFor={`${id}-fragmento`} className={claseEtiqueta}>Fragmento con error</label>
        <input id={`${id}-fragmento`} className={campo} value={fragmento} onChange={(e) => setFragmento(e.target.value)} />
      </div>

      <div>
        <p className={claseEtiqueta}>Etiqueta (se deriva de las casillas)</p>
        <output
          aria-label="Etiqueta derivada"
          className={`flex items-center gap-2 rounded-md border px-4 py-2 font-semibold ${con ? "border-con-error bg-con-error-fondo text-con-error" : "border-sin-error bg-sin-error-fondo text-sin-error"}`}
        >
          {con ? <IconoCruz /> : <IconoCheck />}
          {etiqueta}
        </output>
      </div>

      <fieldset>
        <legend className={claseEtiqueta}>Dudas</legend>
        <Casilla etiqueta="No verificable con el perfil" marcada={noVerificable} onCambio={setNoVerificable} />
        <Casilla etiqueta="Tengo dudas" marcada={duda} onCambio={setDuda} />
      </fieldset>

      <div>
        <label htmlFor={`${id}-notas`} className={claseEtiqueta}>Notas</label>
        <textarea id={`${id}-notas`} className={`${campo} min-h-[5rem]`} value={notas} onChange={(e) => setNotas(e.target.value)} />
        <p className={`mt-1 ${textoSuave}`}>Opcional. Explique la duda o el criterio aplicado.</p>
      </div>

      {error && <MensajeError error={error} />}
      <button type="submit" className={boton} disabled={guardando} aria-busy={guardando}>
        {guardando ? "Guardando…" : "Guardar y siguiente"}
      </button>
    </form>
  );
}
