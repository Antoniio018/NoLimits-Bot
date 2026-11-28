from src.services.workout_parser import parse_workout_prompt


def test_parse_workout_prompt_extracts_sets_reps_distance_rest():
    prompt = "Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, 400m farmer carry descanso 60s"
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
