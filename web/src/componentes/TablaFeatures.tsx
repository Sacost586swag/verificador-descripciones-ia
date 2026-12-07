import { formatoNumero } from "./textos";

export default function TablaFeatures({ features }: { features: Record<string, number> }) {
  const filas = Object.entries(features).sort(([a], [b]) => a.localeCompare(b));
  if (filas.length === 0) return <p className="text-texto-suave">Sin features para esta verificación.</p>;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Features de la decisión">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">Features con los que decidió el verificador</caption>
        <thead>
          <tr className="border-b border-borde">
            <th scope="col" className="py-2 pr-4 text-sm">Feature</th>
            <th scope="col" className="py-2 text-right text-sm">Valor</th>
          </tr>
        </thead>
        <tbody>
          {filas.map(([nombre, valor]) => (
            <tr key={nombre} className="border-b border-linea">
              <th scope="row" className="py-1.5 pr-4 font-normal"><code>{nombre}</code></th>
              <td className="py-1.5 text-right">{formatoNumero(valor)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
