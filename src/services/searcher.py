from rapidfuzz import fuzz


def buscar_entrenamientos(datos: list, termino: str, umbral: int = 65) -> list:
    termino = termino.lower().strip()
    resultados = []

    for entrenamiento in datos:
        tags_str = " ".join(entrenamiento.get("tags", []))
        texto = " ".join([
            entrenamiento.get("tipo", ""),
            entrenamiento.get("subtipo", ""),
            entrenamiento.get("nombre", ""),
            tags_str,
            entrenamiento.get("descripcion", ""),
        ]).lower()

        ratio = fuzz.token_set_ratio(termino, texto)

        if ratio >= umbral:
            resultados.append(entrenamiento)

    return resultados
