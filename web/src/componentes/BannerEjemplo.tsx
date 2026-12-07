import { createContext, useContext } from "react";

/** App lo pone en true cuando ya muestra el banner global, para que una vista no lo repita. */
export const BannerGlobal = createContext(false);
export const useBannerGlobal = () => useContext(BannerGlobal);

export default function BannerEjemplo() {
  return (
    <div role="status" className="sticky top-0 z-50 border-b border-aviso bg-aviso-fondo px-4 py-2 text-center font-semibold text-aviso">
      EJEMPLO DE PRUEBA
      <span className="ml-2 font-normal">Estos datos no son reales y no se usan en resultados.</span>
    </div>
  );
}
