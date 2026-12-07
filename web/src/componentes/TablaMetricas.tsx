import { Fragment } from "react";
import type { Etiqueta, MetricasModelo } from "../tipos/api";
import { formatoNumero } from "./textos";

const valor = (n: number | null) => formatoNumero(n, "indefinida");
const CLASES: Etiqueta[] = ["con_error", "sin_error"];

export default function TablaMetricas({ modelos }: { modelos: Record<string, MetricasModelo> }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Métricas por modelo">
      <table className="w-full min-w-[56rem] border-collapse text-right">
        <caption className="sr-only">Métricas por clase y macro, por modelo, sobre el test retenido</caption>
        <thead>
          <tr className="border-b border-borde">
            <th scope="col" rowSpan={2} className="py-2 pr-4 text-left text-sm">Modelo</th>
            <th scope="col" rowSpan={2} className="px-2 py-2 text-sm">Exactitud</th>
            {CLASES.map((c) => <th key={c} scope="colgroup" colSpan={3} className="px-2 py-1 text-center text-sm"><code>{c}</code></th>)}
            <th scope="colgroup" colSpan={3} className="px-2 py-1 text-center text-sm">Macro</th>
          </tr>
          <tr className="border-b border-borde">
            {[...CLASES, "macro"].flatMap((g) => ["Precisión", "Recall", "F1"].map((m) => (
              <th key={`${g}${m}`} scope="col" className="px-2 py-1 text-sm">{m}</th>
            )))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(modelos).map(([nombre, m]) => (
            <tr key={nombre} className="border-b border-linea">
              <th scope="row" className="py-2 pr-4 text-left font-normal"><code>{nombre}</code></th>
              <td className="px-2 py-2">{valor(m.accuracy)}</td>
              {CLASES.map((c) => (
                <Fragment key={c}>
                  <td className="px-2 py-2">{valor(m.por_clase[c].precision)}</td>
                  <td className="px-2 py-2">{valor(m.por_clase[c].recall)}</td>
                  <td className="px-2 py-2">{valor(m.por_clase[c].f1)}</td>
                </Fragment>
              ))}
              <td className="px-2 py-2">{valor(m.macro.precision)}</td>
              <td className="px-2 py-2">{valor(m.macro.recall)}</td>
              <td className="px-2 py-2">{valor(m.macro.f1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
