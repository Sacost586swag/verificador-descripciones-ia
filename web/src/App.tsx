import { useEffect, useState } from "react";
import { obtenerSalud } from "./api/cliente";
import LimiteError from "./componentes/LimiteError";
import BannerEjemplo, { BannerGlobal } from "./componentes/BannerEjemplo";
import Anotar from "./vistas/Anotar";
import Resultados from "./vistas/Resultados";
import Verificar from "./vistas/Verificar";

const VISTAS = [
  { ruta: "verificar", titulo: "Verificar", resumen: "Compare la descripción de una columna con el perfil de verdad de sus datos." },
  { ruta: "resultados", titulo: "Resultados", resumen: "Evaluación del verificador sobre el test retenido, tal como la calcula el repositorio." },
  { ruta: "anotar", titulo: "Anotar", resumen: "Anotación ciega: no se muestra el modelo generador ni el veredicto de las reglas." },
] as const;

type Ruta = (typeof VISTAS)[number]["ruta"];

function rutaActual(): Ruta {
  const ruta = window.location.hash.replace(/^#\//, "");
  return VISTAS.find((v) => v.ruta === ruta)?.ruta ?? "verificar";
}

export default function App() {
  const [ruta, setRuta] = useState<Ruta>(rutaActual);
  const [fixture, setFixture] = useState(false);

  useEffect(() => {
    let vigente = true;
    // Si la API no responde, cada vista muestra su propio error; el banner solo depende de datos_origen.
    obtenerSalud().then((s) => vigente && setFixture(s.datos_origen === "fixture"), () => {});
    return () => { vigente = false; };
  }, []);

  useEffect(() => {
    const alCambiar = () => setRuta(rutaActual());
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  const vista = VISTAS.find((v) => v.ruta === ruta) ?? VISTAS[0];
  return (
    <BannerGlobal.Provider value={fixture}>
      <div className="min-h-screen bg-fondo font-cuerpo text-texto">
        {fixture && <BannerEjemplo />}
        <a href="#contenido" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-superficie focus:px-4 focus:py-2">
          Saltar al contenido
        </a>
        <header className="border-b border-linea bg-superficie">
          <div className="mx-auto flex max-w-contenido flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
            <p className="font-titulo text-xl font-semibold">
              Verificador de descripciones <span className="font-cuerpo text-sm font-normal text-texto-suave">Tema IA5</span>
            </p>
            <nav aria-label="Vistas" className="flex gap-2">
              {VISTAS.map((v) => (
                <a
                  key={v.ruta}
                  href={`#/${v.ruta}`}
                  aria-current={v.ruta === ruta ? "page" : undefined}
                  className={`inline-flex min-h-[44px] items-center rounded-md px-4 font-semibold no-underline transition-colors duration-estado ${
                    v.ruta === ruta ? "bg-acento-suave text-acento" : "text-texto hover:bg-hundido"
                  }`}
                >
                  {v.titulo}
                </a>
              ))}
            </nav>
          </div>
        </header>
        <main id="contenido" tabIndex={-1} className="mx-auto max-w-contenido px-4 py-8 sm:px-6">
          <h1>{vista.titulo}</h1>
          <p className="mb-8 mt-2 max-w-[70ch] text-texto-suave">{vista.resumen}</p>
          <LimiteError key={ruta}>
            {ruta === "verificar" ? <Verificar /> : ruta === "resultados" ? <Resultados /> : <Anotar />}
          </LimiteError>
        </main>
      </div>
    </BannerGlobal.Provider>
  );
}
