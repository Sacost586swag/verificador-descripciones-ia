export default function EstadoVacio({ titulo, mensaje, comando }: { titulo: string; mensaje: string; comando?: string }) {
  return (
    <div className="rounded-lg border border-dashed border-borde bg-hundido p-6">
      <h3>{titulo}</h3>
      <p className="mt-2 max-w-[70ch] text-texto-suave">{mensaje}</p>
      {comando && (
        <p className="mt-4">
          Comando: <code className="rounded-sm border border-linea bg-superficie px-2 py-1">{comando}</code>
        </p>
      )}
    </div>
  );
}
