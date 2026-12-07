import { useEffect, useState } from "react";

const VISTAS = [
  { ruta: "verificar", titulo: "Verificar" },
  { ruta: "resultados", titulo: "Resultados" },
  { ruta: "anotar", titulo: "Anotar" },
] as const;

type Ruta = (typeof VISTAS)[number]["ruta"];

function rutaActual(): Ruta {
  const ruta = window.location.hash.replace(/^#\//, "");
  return VISTAS.find((v) => v.ruta === ruta)?.ruta ?? "verificar";
}

export default function App() {
  const [ruta, setRuta] = useState<Ruta>(rutaActual);

  useEffect(() => {
    const alCambiar = () => setRuta(rutaActual());
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  const vista = VISTAS.find((v) => v.ruta === ruta);
  return (
    <>
      <nav aria-label="Vistas">
        {VISTAS.map((v) => (
          <a key={v.ruta} href={`#/${v.ruta}`} aria-current={v.ruta === ruta ? "page" : undefined}>
            {v.titulo}
          </a>
        ))}
      </nav>
      <main>
        <h1>{vista?.titulo}</h1>
      </main>
    </>
  );
}
