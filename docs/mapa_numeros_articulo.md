# Mapa de números del artículo

Regla (`.kiro/steering/integridad-academica.md`, regla 4): todo número, figura o tabla del artículo sale de un comando ejecutable del repositorio. Una cifra sin fila en esta tabla no entra al artículo.

Cómo llenarla (la llenan personas, nunca un agente):

1. Copie el número tal como aparecerá en el artículo.
2. Escriba el comando que lo produce y el archivo donde queda.
3. Escriba la clave dentro de `reports/metrics.json` (por ejemplo `test.random_forest.macro.f1`) o la columna de la tabla de `reports/tablas/`.
4. Ejecute `python -m ia5 reproduce` y anote la fecha y su nombre.

Mientras la tabla no tenga filas, `python -m ia5 reproduce --check` lo avisa.

| numero_o_figura | seccion | valor | comando | archivo | clave | fecha_verificacion | verificado_por |
|---|---|---|---|---|---|---|---|
