from src.services.searcher import buscar_entrenamientos


def test_encuentra_coincidencia_por_tag():
    datos = [
        {
            "archivo": "a.pdf",
            "tipo": "carrera",
            "subtipo": "series",
            "nombre": "prueba",
            "tags": ["fartlek"],
            "descripcion": "",
        },
        {
            "archivo": "b.pdf",
            "tipo": "carrera",
            "subtipo": "series",
            "nombre": "prueba",
            "tags": ["rodaje"],
            "descripcion": "",
        },
    ]
    resultado = buscar_entrenamientos(datos, "fartlek")
    assert len(resultado) == 1
    assert resultado[0]["archivo"] == "a.pdf"


def test_no_devuelve_resultados_sin_coincidencia():
    datos = [
        {"archivo": "a.pdf", "tipo": "carrera", "subtipo": "series",
         "nombre": "prueba", "tags": [], "descripcion": "rodaje suave"}
    ]
    assert buscar_entrenamientos(datos, "zzzzzz") == []


def test_tolerante_a_mayusculas_y_espacios():
    datos = [
        {"archivo": "a.pdf", "tipo": "Carrera", "subtipo": "Series",
         "nombre": "Prueba", "tags": [], "descripcion": ""}
    ]
    assert buscar_entrenamientos(datos, "  CARRERA  ") == datos
