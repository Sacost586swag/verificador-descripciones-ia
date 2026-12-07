import type { MatrizConfusion as Matriz } from "../tipos/api";
import { formatoNumero } from "./textos";

type Modo = "absoluta" | "normalizada";

// Intensidad secundaria (nivel 0 a 3); el numero siempre esta escrito en la celda.
const nivel = (fraccion: number) => (fraccion <= 0.25 ? 0 : fraccion <= 0.5 ? 1 : fraccion <= 0.75 ? 2 : 3);
const FONDO = ["bg-matriz-0", "bg-matriz-1", "bg-matriz-2", "bg-matriz-3"] as const;

function Tabla({ matriz, modo, titulo }: { matriz: Matriz; modo: Modo; titulo: string }) {
  const datos = modo === "absoluta" ? matriz.absoluta : matriz.normalizada;
  const maximo = Math.max(1, ...matriz.absoluta.flat());
  return (
    <table className="w-full border-collapse text-center">
      <caption className="mb-2 text-left font-semibold">
        {titulo} · {modo === "absoluta" ? "absoluta" : "normalizada por fila"}
      </caption>
      <thead>
        <tr>
          <th scope="col" colSpan={2}><span className="sr-only">Clases</span></th>
          <th scope="colgroup" colSpan={2} className="pb-1 text-sm font-semibold text-texto-suave">Etiqueta predicha</th>
        </tr>
        <tr>
          <th scope="col" colSpan={2}><span className="sr-only">Clases</span></th>
          {matriz.etiquetas.map((e) => (
            <th key={e} scope="col" className="border border-borde bg-hundido px-3 py-2"><code>{e}</code></th>
          ))}
        </tr>
      </thead>
      <tbody>
        {matriz.etiquetas.map((real, i) => (
          <tr key={real}>
            {i === 0 && (
              <th scope="rowgroup" rowSpan={matriz.etiquetas.length} className="w-10 text-sm font-semibold text-texto-suave [writing-mode:vertical-rl] rotate-180">
                Etiqueta real (anotación manual)
              </th>
            )}
            <th scope="row" className="border border-borde bg-hundido px-3 py-2 text-left"><code>{real}</code></th>
            {matriz.etiquetas.map((pred, j) => {
              const valor = datos[i]?.[j];
              if (valor === null || valor === undefined) {
                return (
                  <td key={pred} className="border border-borde bg-hundido px-3 py-4 text-xl text-texto-suave">
                    <span role="img" aria-label="sin datos en esta fila">—</span>
                  </td>
                );
              }
              const fraccion = modo === "absoluta" ? valor / maximo : valor;
              return (
                <td key={pred} className={`border border-borde px-3 py-4 text-xl font-semibold text-texto ${FONDO[nivel(fraccion)]}`}>
                  {modo === "absoluta" ? valor.toLocaleString("es") : formatoNumero(valor)}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function MatrizConfusion({ matriz, modo, titulo }: { matriz: Matriz; modo: Modo | "ambas"; titulo: string }) {
  const modos: Modo[] = modo === "ambas" ? ["absoluta", "normalizada"] : [modo];
  return (
    <div className={modos.length > 1 ? "grid gap-8 lg:grid-cols-2" : ""}>
      {modos.map((m) => <Tabla key={m} matriz={matriz} modo={m} titulo={titulo} />)}
    </div>
  );
}
