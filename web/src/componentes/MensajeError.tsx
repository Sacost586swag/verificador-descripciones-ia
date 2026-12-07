import type { ErrorApi } from "../api/cliente";
import { IconoAviso } from "./Iconos";

export default function MensajeError({ error }: { error: ErrorApi }) {
  return (
    <p role="alert" className="flex items-start gap-3 rounded-md border border-con-error bg-con-error-fondo p-4 text-con-error">
      <span className="mt-0.5 shrink-0"><IconoAviso /></span>
      <span>{error.message}</span>
    </p>
  );
}
