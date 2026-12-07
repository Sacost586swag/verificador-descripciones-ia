import { formatoNumero } from "./textos";

export interface DatoBarra { etiqueta: string; valor: number; ic: [number, number] | null }

/** Barras en SVG hecho a mano: el valor va escrito junto a cada barra; el SVG es solo apoyo visual. */
export default function BarrasTasa({ titulo, datos }: { titulo: string; datos: DatoBarra[] }) {
  // Las tasas van de 0 a 1: la escala es fija y el ancho se acota; un valor fuera de rango se escribe y se avisa, no se dibuja desbordado.
  const escala = 1;
  const ancho = (v: number) => Math.min(100, Math.max(0, (v / escala) * 100));
  return (
    <figure>
      <figcaption className="mb-3 font-semibold">{titulo}</figcaption>
      <ul className="space-y-3">
        {datos.map((d) => (
          <li key={d.etiqueta} className="grid grid-cols-[minmax(8rem,14rem)_1fr_auto] items-center gap-3">
            <span className="break-words">{d.etiqueta}</span>
            <svg viewBox="0 0 100 14" preserveAspectRatio="none" className="h-5 w-full" aria-hidden="true">
              <rect x="0" y="0" width="100" height="14" className="fill-hundido" />
              <rect x="0" y="0" width={ancho(d.valor)} height="14" className="fill-acento" />
              {d.ic && (
                <g className="stroke-texto" strokeWidth="1.5" vectorEffect="non-scaling-stroke">
                  <line x1={ancho(d.ic[0])} x2={ancho(d.ic[1])} y1="7" y2="7" />
                  <line x1={ancho(d.ic[0])} x2={ancho(d.ic[0])} y1="3" y2="11" />
                  <line x1={ancho(d.ic[1])} x2={ancho(d.ic[1])} y1="3" y2="11" />
                </g>
              )}
            </svg>
            <span className="text-right font-semibold">
              {formatoNumero(d.valor)}
              {(d.valor < 0 || d.valor > 1) && <span className="ml-2 font-normal text-aviso">fuera de 0 a 1</span>}
              {d.ic && <span className="ml-2 font-normal text-texto-suave">[{formatoNumero(d.ic[0])}; {formatoNumero(d.ic[1])}]</span>}
            </span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
