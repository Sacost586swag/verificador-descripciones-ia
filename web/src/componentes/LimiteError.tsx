import { Component, type ReactNode } from "react";

interface Estado { fallo: boolean }

/** Evita la pantalla en blanco si una vista lanza al renderizar. */
export default class LimiteError extends Component<{ children: ReactNode }, Estado> {
  override state: Estado = { fallo: false };

  static getDerivedStateFromError(): Estado {
    return { fallo: true };
  }

  override componentDidCatch(error: unknown) {
    console.error(error);
  }

  override render() {
    if (!this.state.fallo) return this.props.children;
    return (
      <div role="alert" className="rounded-md border border-con-error bg-con-error-fondo p-4 text-con-error">
        <p>Ocurrió un error inesperado en la interfaz. Recargue la página; si persiste, avise al grupo.</p>
        <button type="button" className="mt-3 min-h-[44px] rounded-md border border-con-error bg-superficie px-5 font-semibold" onClick={() => window.location.reload()}>
          Recargar la página
        </button>
      </div>
    );
  }
}
