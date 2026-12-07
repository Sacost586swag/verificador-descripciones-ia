// Declaración mínima para leer archivos en pruebas sin añadir @types/node.
declare module "node:fs" {
  export function readFileSync(ruta: string, codificacion: "utf8"): string;
}
