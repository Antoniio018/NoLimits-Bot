"""Batería de tests del parser de entrenamientos (src/services/workout_parser.py)."""

import pytest

from src.services.workout_parser import parse_workout_prompt


def ejercicios(workout):
    """Aplana todos los ejercicios del Workout."""
    return [e for b in workout.blocks for e in b.exercises]


def uno(prompt):
    exs = ejercicios(parse_workout_prompt(prompt))
    assert len(exs) == 1, f"se esperaba 1 ejercicio, hay {len(exs)}: {[e.name for e in exs]}"
    return exs[0]


# --------------------------------------------------------------------------
# 1. Entradas inválidas
# --------------------------------------------------------------------------
@pytest.mark.parametrize("vacio", ["", "   ", "\n\n", None])
def test_prompt_vacio_lanza_valueerror(vacio):
    with pytest.raises(ValueError):
        parse_workout_prompt(vacio)


def test_texto_sin_estructura_se_trata_como_un_ejercicio():
    w = parse_workout_prompt("movilidad de cadera")
    assert len(ejercicios(w)) == 1


# --------------------------------------------------------------------------
# 2. Series x repeticiones
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "texto,sets,reps,nombre",
    [
        ("4x8 sentadilla", "4", "8", "sentadilla"),
        ("4X8 sentadilla", "4", "8", "sentadilla"),
        ("4×8 sentadilla", "4", "8", "sentadilla"),
        ("4 x 8 sentadilla", "4", "8", "sentadilla"),
        ("sentadilla 4x8", "4", "8", "sentadilla"),
        ("3x8-10 press banca", "3", "8-10", "press banca"),
    ],
)
def test_series_por_repeticiones(texto, sets, reps, nombre):
    e = uno(texto)
    assert (e.sets, e.reps, e.name) == (sets, reps, nombre)


# --------------------------------------------------------------------------
# 3. Series x duración / distancia pegadas (BUG conocido: \b tras el número)
# --------------------------------------------------------------------------
def test_series_por_segundos_pegado():
    e = uno("3x30s plancha")
    assert e.sets == "3"
    assert e.duration == "30s"
    assert e.name == "plancha"


def test_series_por_metros_pegado():
    e = uno("4x400m series cuesta")
    assert e.sets == "4"
    assert e.distance == "400m"
    assert "4x400m" not in e.name


def test_series_por_minutos_pegado():
    e = uno("5x3min umbral")
    assert e.sets == "5"
    assert e.duration == "3min"
    assert e.name == "umbral"


def test_series_por_kilometros():
    e = uno("2x1km tempo")
    assert e.sets == "2"
    assert e.distance == "1km"


# --------------------------------------------------------------------------
# 4. Series / rondas / reps por separado
# --------------------------------------------------------------------------
def test_series_solo():
    e = uno("3 series dominadas")
    assert e.sets == "3" and e.name == "dominadas"


def test_rondas():
    w = parse_workout_prompt("5 rondas burpees")
    e = uno("5 rondas burpees")
    assert w.blocks[0].rounds == "5"
    assert e.sets is None and e.name == "burpees"


def test_reps_solo():
    e = uno("12 reps flexiones")
    assert e.reps == "12" and e.name == "flexiones"


# --------------------------------------------------------------------------
# 5. Descansos
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "texto,descanso",
    [
        ("4x8 sentadilla descanso 90s", "90s"),
        ("4x8 sentadilla descanso de 90s", "90s"),
        ("4x8 sentadilla descanso 90 seg", "90 s"),
        ("4x8 sentadilla descanso 2min", "2min"),
        ("4x8 sentadilla rest 60s", "60s"),
    ],
)
def test_descansos(texto, descanso):
    assert uno(texto).rest == descanso


def test_el_descanso_no_se_confunde_con_duracion():
    e = uno("4x8 sentadilla descanso 90s")
    assert e.duration is None
    assert e.rest == "90s"


# --------------------------------------------------------------------------
# 6. Duración y distancia sueltas
# --------------------------------------------------------------------------
def test_duracion_suelta():
    e = uno("10 min bici")
    assert e.duration == "10 min" and e.name == "bici"


def test_duracion_con_decimal_y_coma():
    assert uno("1,5 min saltos").duration == "1.5 min"


def test_distancia_suelta():
    e = uno("5 km rodaje")
    assert e.distance == "5 km" and e.name == "rodaje"


def test_distancia_en_metros():
    assert uno("800 m remo").distance == "800 m"


# --------------------------------------------------------------------------
# 7. Bloques
# --------------------------------------------------------------------------
def test_bloques_con_cabecera():
    w = parse_workout_prompt(
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla; Core: 3x30 plancha"
    )
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal", "Core"]
    assert [len(b.exercises) for b in w.blocks] == [1, 1, 1]


def test_bloques_en_lineas_separadas():
    w = parse_workout_prompt("Calentamiento:\n10 min bici\nPrincipal:\n4x8 sentadilla")
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal"]


def test_cabecera_en_ingles():
    w = parse_workout_prompt("Warm up: 5 min row; Cool down: 5 min walk")
    assert [b.name.lower() for b in w.blocks] == ["warm up", "cool down"]


def test_sin_cabecera_un_solo_bloque_por_defecto():
    w = parse_workout_prompt("4x8 sentadilla\n3x10 press banca")
    assert len(w.blocks) == 1 and w.blocks[0].name == "Bloque principal"


def test_bloque_vacio_no_se_genera():
    w = parse_workout_prompt("Calentamiento:\nPrincipal: 4x8 sentadilla")
    assert all(b.exercises or b.notes for b in w.blocks)


# --------------------------------------------------------------------------
# 8. Varios ejercicios en una misma línea (BUG conocido: comas sin cabecera)
# --------------------------------------------------------------------------
def test_varios_ejercicios_separados_por_coma_sin_cabecera():
    nombres = [e.name for e in ejercicios(parse_workout_prompt("3x10 press banca, 4x8 sentadilla"))]
    assert nombres == ["press banca", "sentadilla"]


def test_varios_ejercicios_separados_por_coma_con_cabecera():
    w = parse_workout_prompt("Principal: 4x8 sentadilla, 3x10 press banca, 3x12 remo")
    assert [e.name for e in ejercicios(w)] == ["sentadilla", "press banca", "remo"]


def test_varios_ejercicios_con_punto_y_coma_y_saltos_de_linea():
    w = parse_workout_prompt("4x8 sentadilla; 3x10 press banca\n3x12 remo")
    assert len(ejercicios(w)) == 3


def test_comas_dentro_del_nombre_no_parten_el_ejercicio():
    e = uno("3x10 press banca, agarre estrecho")
    assert "press banca" in e.name


# --------------------------------------------------------------------------
# 9. Rondas con lista de ejercicios (BUG conocido)
# --------------------------------------------------------------------------
def test_rondas_con_varios_ejercicios():
    w = parse_workout_prompt("Metcon: 5 rondas 12 burpees, 10 dominadas")
    nombres = [e.name for e in ejercicios(w)]
    assert any("burpees" in n for n in nombres)
    assert any("dominadas" in n for n in nombres)
    assert len(nombres) == 2


# --------------------------------------------------------------------------
# 10. Normalización del nombre
# --------------------------------------------------------------------------
def test_no_se_pierden_preposiciones_significativas():
    # "sentadilla con salto" es otro ejercicio que "sentadilla salto"
    assert uno("4x8 sentadilla con salto").name == "sentadilla con salto"


def test_peso_no_contamina_el_nombre():
    e = uno("4x8 sentadilla 80kg")
    assert e.name == "sentadilla"


def test_numeracion_de_lista_se_elimina():
    assert uno("1. 4x8 sentadilla").name == "sentadilla"
    assert uno("- 4x8 sentadilla").name == "sentadilla"
    assert uno("• 4x8 sentadilla").name == "sentadilla"


def test_el_numero_inicial_de_las_series_no_se_confunde_con_lista():
    e = uno("4x8 sentadilla")
    assert e.sets == "4"


def test_acentos_y_mayusculas_se_conservan():
    assert uno("3x10 Elevación de talones").name.lower().startswith("elevación")


def test_espacios_y_tabuladores_extra():
    e = uno("   4x8      sentadilla   \t")
    assert e.name == "sentadilla"


# --------------------------------------------------------------------------
# 11. Robustez
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "hostil",
    [
        "x" * 5000,
        "4x8 " * 300,
        ";;;;;;;;;;",
        ":::::",
        "descanso descanso descanso",
        "4x4x4x4x4",
        "999999999999x999999999999 sentadilla",
        "<b>negrita</b> 4x8 sentadilla",
    ],
)
def test_entradas_hostiles_no_rompen_ni_cuelgan(hostil):
    w = parse_workout_prompt(hostil)
    assert w.blocks


def test_prompt_largo_termina_en_tiempo_razonable():
    import time

    t0 = time.perf_counter()
    parse_workout_prompt(("4x8 sentadilla descanso 90s; " * 200))
    assert time.perf_counter() - t0 < 2.0


# --------------------------------------------------------------------------
# 12. Metadatos del Workout
# --------------------------------------------------------------------------
def test_titulo_por_defecto_y_personalizado():
    assert parse_workout_prompt("4x8 sentadilla").title == "Entrenamiento generado"
    assert parse_workout_prompt("4x8 sentadilla", title="Pierna").title == "Pierna"


def test_se_conserva_el_prompt_original():
    assert parse_workout_prompt("  4x8 sentadilla  ").source_prompt == "4x8 sentadilla"


# --------------------------------------------------------------------------
# 13. Caso completo (el ejemplo de la ayuda del bot)
# --------------------------------------------------------------------------
def test_ejemplo_de_la_ayuda_del_bot():
    w = parse_workout_prompt(
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
        "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s"
    )
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal", "Core"]
    cal, ppal, core = (b.exercises for b in w.blocks)
    assert (cal[0].name, cal[0].duration) == ("bici", "10 min")
    assert [(e.name, e.sets, e.reps, e.rest) for e in ppal] == [
        ("sentadilla", "4", "8", "90s"),
        ("press banca", "3", "10", "60s"),
    ]
    assert (core[0].name, core[0].sets, core[0].duration, core[0].rest) == (
        "plancha",
        "3",
        "30s",
        "30s",
    )


def test_to_telegram_text_incluye_todos_los_ejercicios():
    w = parse_workout_prompt("Principal: 4x8 sentadilla; Core: 3x30s plancha")
    texto = w.to_telegram_text()
    assert "sentadilla" in texto and "plancha" in texto
