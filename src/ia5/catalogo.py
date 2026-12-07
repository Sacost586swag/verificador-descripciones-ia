TIPOS_ERROR = ("RANGO_FECHAS", "UNIDADES", "VALOR_INEXISTENTE", "TIPO_COLUMNA", "CIFRAS")
COLUMNAS_ERR = tuple(f"err_{t}" for t in TIPOS_ERROR)

# Definiciones copiadas de docs/guia_anotacion.md §5 (la prueba comprueba los códigos, no el texto).
CATALOGO = {
    "RANGO_FECHAS": {"nombre": "Rango de fechas", "definicion": "La descripción afirma un período, una fecha o un año que no coincide con el intervalo real de la columna temporal (mínimo a máximo)."},
    "UNIDADES": {"nombre": "Unidades", "definicion": "La descripción atribuye a la columna una unidad o escala distinta de la que confirma el diccionario oficial."},
    "VALOR_INEXISTENTE": {"nombre": "Valor inexistente", "definicion": "La descripción cita un valor (categoría, código, etiqueta) que no aparece en la columna."},
    "TIPO_COLUMNA": {"nombre": "Tipo de columna", "definicion": "La descripción declara para la columna un tipo o una naturaleza incompatible con el tipo lógico del perfil."},
    "CIFRAS": {"nombre": "Cifras", "definicion": "La descripción da una cifra falsa para una propiedad medible de la columna: máximo, conteo, porcentaje de nulos (y mínimo, media y mediana, pendiente de confirmar)."},
}
