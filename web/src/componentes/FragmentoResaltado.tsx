import type { Fragmento, TipoError } from "../tipos/api";
import { NOMBRE_TIPO } from "./textos";

type FragmentoTipado = Fragmento & { tipo: TipoError };
interface Rango { inicio: number; fin: number; tipos: TipoError[] }

function unir(rangos: Rango[]): Rango[] {
  const salida: Rango[] = [];
  for (const r of [...rangos].sort((a, b) => a.inicio - b.inicio)) {
    const ultimo = salida[salida.length - 1];
    if (ultimo && r.inicio < ultimo.fin) {
      ultimo.fin = Math.max(ultimo.fin, r.fin);
      ultimo.tipos = [...new Set([...ultimo.tipos, ...r.tipos])];
    } else {
      salida.push({ ...r, tipos: [...r.tipos] });
    }
  }
  return salida;
}

/** Resalta fragmentos por posicion de punto de codigo (igual que Python), no por unidad UTF-16. */
export default function FragmentoResaltado({ descripcion, fragmentos }: { descripcion: string; fragmentos: FragmentoTipado[] }) {
  const letras = Array.from(descripcion);
  const validos: Rango[] = [];
  let ignorados = 0;
  for (const f of fragmentos) {
    const bien = Number.isInteger(f.inicio) && Number.isInteger(f.fin) && f.inicio >= 0 && f.inicio < f.fin && f.fin <= letras.length;
    if (bien) validos.push({ inicio: f.inicio, fin: f.fin, tipos: [f.tipo] });
    else ignorados += 1;
  }

  const partes: React.ReactNode[] = [];
  let cursor = 0;
  unir(validos).forEach((r, i) => {
    if (r.inicio > cursor) partes.push(letras.slice(cursor, r.inicio).join(""));
    const tipos = r.tipos.map((t) => NOMBRE_TIPO[t]).join(", ");
    partes.push(
      <span key={i}>
        <span className="sr-only">Error de tipo {tipos}: </span>
        <mark className="marca-fragmento rounded-sm px-0.5">{letras.slice(r.inicio, r.fin).join("")}</mark>
      </span>,
    );
    cursor = r.fin;
  });
  if (cursor < letras.length) partes.push(letras.slice(cursor).join(""));

  return (
    <div>
      <p className="whitespace-pre-wrap leading-relaxed">{partes}</p>
      {ignorados > 0 && (
        <p role="note" className="mt-2 text-sm text-aviso">
          {ignorados} {ignorados === 1 ? "fragmento fuera de rango ignorado" : "fragmentos fuera de rango ignorados"}.
        </p>
      )}
    </div>
  );
}
