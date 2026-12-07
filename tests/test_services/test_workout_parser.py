import pytest

from src.services.workout_parser import parse_workout_prompt


def test_parse_workout_prompt_extracts_sets_reps_distance_rest():
    prompt = (
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
        "400m farmer carry descanso 60s"
    )
    workout = parse_workout_prompt(prompt)

    assert workout.title == "Entrenamiento generado"
    assert len(workout.blocks) == 2
    assert workout.blocks[0].name.lower().startswith("calentamiento")
    assert workout.blocks[1].exercises[0].sets == "4"
    assert workout.blocks[1].exercises[0].reps == "8"
    assert "sentadilla" in workout.blocks[1].exercises[0].name.lower()
    assert workout.blocks[1].exercises[0].rest == "90s"
    assert workout.blocks[1].exercises[1].distance == "400m"
    assert workout.blocks[1].exercises[1].rest == "60s"


def test_parse_workout_prompt_extrae_titulo_al_inicio():
    workout = parse_workout_prompt("Título: Pecho + Bíceps | 3x10 press banca")
    assert workout.title == "Pecho + Bíceps"
    assert workout.blocks[0].exercises[0].name == "press banca"


def test_parse_workout_prompt_extrae_titulo_con_punto_y_coma():
    workout = parse_workout_prompt("Título: Pierna; 4x8 sentadilla")
    assert workout.title == "Pierna"
    assert workout.blocks[0].exercises[0].name == "sentadilla"


def test_titulo_puede_terminar_en_salto_de_linea():
    workout = parse_workout_prompt("Título: Pierna\n4x8 sentadilla")

    assert workout.title == "Pierna"
    assert workout.blocks[0].exercises[0].name == "sentadilla"


def test_parse_workout_prompt_titulo_solo_se_extrae_al_inicio():
    workout = parse_workout_prompt("Principal: 4x8 sentadilla | Título: Pierna")
    assert workout.title == "Entrenamiento generado"


def test_parse_workout_prompt_fallback_single_exercise():
    workout = parse_workout_prompt("Movilidad general")
    assert len(workout.blocks) == 1
    assert workout.blocks[0].exercises[0].name == "Movilidad general"


def test_workout_to_telegram_text_contains_structure():
    workout = parse_workout_prompt("Principal: 3x10 press banca descanso 60s")
    text = workout.to_telegram_text()
    assert "Entrenamiento generado" in text
    assert "press banca" in text.lower()
    assert "3 x 10" in text or "3 x 10" in text.replace("×", "x")


def test_series_por_segundos_pegado():
    workout = parse_workout_prompt("Core: 3x30s plancha descanso 30s")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.name == "plancha"
    assert ejercicio.sets == "3"
    assert ejercicio.duration == "30s"
    assert ejercicio.rest == "30s"


def test_series_por_metros_pegado():
    workout = parse_workout_prompt("4x400m series cuesta")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.name == "series cuesta"
    assert ejercicio.sets == "4"
    assert ejercicio.distance == "400m"


def test_series_por_minutos_pegado():
    workout = parse_workout_prompt("5x3min umbral")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.name == "umbral"
    assert ejercicio.sets == "5"
    assert ejercicio.duration == "3min"
    assert ejercicio.distance is None


def test_series_por_kilometros_pegado():
    workout = parse_workout_prompt("2x1km tempo")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.name == "tempo"
    assert ejercicio.sets == "2"
    assert ejercicio.distance == "1km"


def test_varios_ejercicios_separados_por_coma_sin_cabecera():
    workout = parse_workout_prompt("3x10 press banca, 4x8 sentadilla con salto")
    ejercicios = workout.blocks[0].exercises

    assert len(ejercicios) == 2
    assert ejercicios[0].name == "press banca"
    assert ejercicios[1].name == "sentadilla con salto"
    assert ejercicios[0].sets == "3"
    assert ejercicios[1].sets == "4"


def test_series_con_espacio_entre_numero_y_unidad():
    workout = parse_workout_prompt("3x30 s plancha")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.sets == "3"
    assert ejercicio.duration == "30s"
    assert ejercicio.name == "plancha"


def test_series_por_metros_con_palabra_completa():
    workout = parse_workout_prompt("4x400 metros series cuesta")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.sets == "4"
    assert ejercicio.distance == "400m"
    assert ejercicio.duration is None


def test_coma_decimal_no_separa_ejercicios():
    workout = parse_workout_prompt("1,5 min saltos")
    ejercicios = workout.blocks[0].exercises

    assert len(ejercicios) == 1
    assert ejercicios[0].name == "saltos"
    assert ejercicios[0].duration == "1.5 min"


@pytest.mark.parametrize(
    ("prompt", "esperados"),
    [
        (
            "3 x 12 biceps polea descanso 60s y 4 x 10 concentrado biceps descanso 90s",
            [
                ("biceps polea", "3", "12", None, None, "60s"),
                ("concentrado biceps", "4", "10", None, None, "90s"),
            ],
        ),
        (
            "3x10 curl descanso 60s Y 3x8 extensión descanso 90s",
            [
                ("curl", "3", "10", None, None, "60s"),
                ("extensión", "3", "8", None, None, "90s"),
            ],
        ),
        (
            "3x10 burpees y 3x8 zancadas y 3x6 dominadas",
            [
                ("burpees", "3", "10", None, None, None),
                ("zancadas", "3", "8", None, None, None),
                ("dominadas", "3", "6", None, None, None),
            ],
        ),
        (
            "4 series sentadilla descanso 60s y 8 reps zancadas descanso 90s",
            [
                ("sentadilla", "4", None, None, None, "60s"),
                ("zancadas", None, "8", None, None, "90s"),
            ],
        ),
        (
            "2 min bicicleta y 3 km carrera y 4 m desplazamiento y 5 seg plancha",
            [
                ("bicicleta", None, None, "2 min", None, None),
                ("carrera", None, None, None, "3 km", None),
                ("desplazamiento", None, None, None, "4 m", None),
                ("plancha", None, None, "5 s", None, None),
            ],
        ),
        (
            "flexiones y extensiones",
            [("flexiones y extensiones", None, None, None, None, None)],
        ),
        (
            "remo y dominadas",
            [("remo y dominadas", None, None, None, None, None)],
        ),
    ],
)
def test_conjuncion_y_separa_solo_antes_de_un_patron_de_carga(prompt, esperados):
    ejercicios = parse_workout_prompt(prompt).blocks[0].exercises

    assert [
        (
            ejercicio.name,
            ejercicio.sets,
            ejercicio.reps,
            ejercicio.duration,
            ejercicio.distance,
            ejercicio.rest,
        )
        for ejercicio in ejercicios
    ] == esperados


def test_y_separa_cuando_la_carga_va_detras_del_nombre():
    ejercicios = parse_workout_prompt("flexiones 10 x 10 y abdominales 12x 2").blocks[0].exercises

    assert [ejercicio.name for ejercicio in ejercicios] == ["flexiones", "abdominales"]
    assert (ejercicios[0].sets, ejercicios[0].reps) == ("10", "10")
    assert (ejercicios[1].sets, ejercicios[1].reps) == ("12", "2")


def test_descanso_no_cuenta_como_carga_para_separar_por_y():
    from src.services.workout_parser import _split_por_y

    assert _split_por_y("flexiones descanso 60s y abdominales descanso 90s") == [
        "flexiones descanso 60s y abdominales descanso 90s"
    ]


def test_no_se_pierde_conector_intermedio():
    workout = parse_workout_prompt("4x8 sentadilla con salto")
    assert workout.blocks[0].exercises[0].name == "sentadilla con salto"


@pytest.mark.parametrize(
    ("prompt", "nombre", "load"),
    [
        ("3x10 press banca 80kg", "press banca", "80kg"),
        ("4x8 sentadilla 100 kg descanso 90s", "sentadilla", "100kg"),
    ],
)
def test_peso_se_guarda_en_load_sin_contaminar_nombre(prompt, nombre, load):
    ejercicio = parse_workout_prompt(prompt).blocks[0].exercises[0]

    assert ejercicio.name == nombre
    assert ejercicio.load == load
    assert ejercicio.notes is None


def test_porcentaje_queda_como_intensidad():
    ejercicio = parse_workout_prompt("press banca al 75%").blocks[0].exercises[0]

    assert ejercicio.name == "press banca"
    assert ejercicio.intensity == "75%"
    assert ejercicio.load is None


def test_load_aparece_en_resumen_y_linea_telegram():
    ejercicio = parse_workout_prompt("3x10 press banca 80kg").blocks[0].exercises[0]

    assert "80kg" in ejercicio.summary_parts()
    assert "80kg" in ejercicio.to_telegram_line()


@pytest.mark.parametrize(
    ("marcador", "orden"),
    [("A1)", 1), ("A1.", 1), ("A2:", 2)],
)
def test_prefijos_superserie_se_separan_del_nombre(marcador, orden):
    ejercicio = parse_workout_prompt(f"{marcador} 3x10 press banca").blocks[0].exercises[0]

    assert ejercicio.name == "press banca"
    assert ejercicio.superset == "A"
    assert ejercicio.superset_order == orden
    assert f"A{orden}: press banca" in ejercicio.to_telegram_line()


def test_linea_telegram_sin_superserie_no_cambia():
    ejercicio = parse_workout_prompt("3x10 press banca").blocks[0].exercises[0]

    assert ejercicio.superset is None
    assert ejercicio.to_telegram_line().startswith("- press banca")


def test_conectores_al_inicio_o_final_se_limpian():
    workout = parse_workout_prompt("4x8 con press banca de")
    ejercicio = workout.blocks[0].exercises[0]

    assert ejercicio.name == "press banca"
    assert ejercicio.sets == "4"


def test_rondas_con_varios_ejercicios_se_dividen():
    workout = parse_workout_prompt("Principal: 5 rondas 12 burpees, 10 dominadas")
    bloque = workout.blocks[0]

    assert bloque.rounds == "5"
    assert [(e.name, e.reps, e.sets) for e in bloque.exercises] == [
        ("burpees", "12", None),
        ("dominadas", "10", None),
    ]


def test_ejemplo_de_la_ayuda_del_bot():
    prompt = (
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
        "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s"
    )
    workout = parse_workout_prompt(prompt)

    assert len(workout.blocks) == 3
    assert workout.blocks[1].exercises[0].sets == "4"
    assert workout.blocks[1].exercises[1].sets == "3"
    assert workout.blocks[2].exercises[0].duration == "30s"


def test_nombres_de_bloque_conservan_siglas():
    workout = parse_workout_prompt("Bloque AMRAP: 5 rondas 10 burpees")
    assert workout.blocks[0].name == "Bloque AMRAP"


def test_prompt_vacio_lanza_value_error():
    with pytest.raises(ValueError, match="vacío"):
        parse_workout_prompt("   ")


def test_entrada_larga_y_hostil_no_crashea():
    prompt = "Principal: " + ", ".join(
        f"3x10 ejercicio {indice} descanso 30s" for indice in range(120)
    )
    workout = parse_workout_prompt(prompt)

    assert len(workout.blocks) == 1
    assert len(workout.blocks[0].exercises) == 120
    assert workout.blocks[0].exercises[-1].name == "ejercicio 119"


def test_amrap_con_limite_y_lista_de_ejercicios():
    workout = parse_workout_prompt("Metcon: AMRAP 12 min: 10 burpees, 15 wall balls")

    bloque = workout.blocks[0]
    assert bloque.format == "AMRAP"
    assert bloque.time_limit == "12 min"
    assert [(ejercicio.name, ejercicio.reps) for ejercicio in bloque.exercises] == [
        ("burpees", "10"),
        ("wall balls", "15"),
    ]


@pytest.mark.parametrize(
    ("prompt", "rondas"),
    [
        ("Metcon: 5 rondas; 12 burpees; 10 dominadas", "5"),
        ("Metcon: 12 burpees, 10 dominadas, 5 rondas", "5"),
        ("3 rounds: 12 burpees, 10 dominadas", "3"),
        ("1 ronda: 12 burpees, 10 dominadas", "1"),
    ],
)
def test_rondas_se_asignan_al_bloque_y_las_reps_se_limpian(prompt, rondas):
    bloque = parse_workout_prompt(prompt).blocks[0]

    assert bloque.rounds == rondas
    assert [(e.name, e.reps, e.sets) for e in bloque.exercises] == [
        ("burpees", "12", None),
        ("dominadas", "10", None),
    ]


def test_reps_promovidas_no_alteran_nombres_que_empiezan_por_numeros():
    bloque = parse_workout_prompt("Metcon: 5 rondas 21 15 9 thrusters").blocks[0]

    assert bloque.rounds == "5"
    assert [(e.name, e.reps) for e in bloque.exercises] == [("21 15 9 thrusters", None)]


def test_emom_con_limite():
    workout = parse_workout_prompt("EMOM 10 min: 5 dominadas")
    bloque = workout.blocks[0]

    assert bloque.format == "EMOM"
    assert bloque.time_limit == "10 min"
    assert bloque.exercises[0].name == "dominadas"


def test_rpe_y_rir_se_guardan_como_intensidad():
    rpe = parse_workout_prompt("4x8 sentadilla @RPE 8").blocks[0].exercises[0]
    rir = parse_workout_prompt("3x5 peso muerto RIR 2").blocks[0].exercises[0]

    assert rpe.intensity == "rpe 8"
    assert rpe.name == "sentadilla"
    assert rir.intensity == "rir 2"
    assert rir.name == "peso muerto"


def test_cabecera_de_bloque_incluye_formato_limite_y_rondas():
    from src.models.workout import WorkoutBlock

    completo = WorkoutBlock(name="Metcon", format="AMRAP", time_limit="12 min", rounds="5")

    assert completo.header() == "Metcon (AMRAP; 12 min; 5 rondas)"
    assert WorkoutBlock(name="Principal").header() == "Principal"
