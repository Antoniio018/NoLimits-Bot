from src.handlers import entreno
from src.models.workout import Exercise, Workout, WorkoutBlock
from src.services.workout_images import ExerciseImageAssignment
from tests.conftest import (
    make_fake_context,
    make_fake_message,
    make_fake_update,
    make_fake_user,
)


def _workout() -> Workout:
    return Workout(
        title="Prueba",
        source_prompt="4x8 sentadilla",
        blocks=[
            WorkoutBlock(
                name="Principal",
                exercises=[Exercise(name="sentadilla", sets="4", reps="8")],
            )
        ],
    )


def _sesion() -> dict:
    return {
        "_version": entreno.VERSION_SESION,
        "workout": _workout(),
        "assignments": [
            ExerciseImageAssignment(
                key="0:0",
                exercise_name="sentadilla",
                asset=None,
                source="sin imagen",
            )
        ],
        "opciones": [],
        "objetivo": None,
        "envio_fallido": False,
        "pagina_ejercicios": 0,
    }


def test_sesion_actual_es_valida():
    assert entreno._sesion_valida(_sesion())


def test_sesion_sin_version_se_descarta_al_recuperarla():
    context = make_fake_context()
    update = make_fake_update(msg=make_fake_message(), user=make_fake_user())
    sesion = _sesion()
    sesion.pop("_version")
    context.user_data[entreno._SESIONES] = {1: sesion}

    assert entreno._obtener_sesion(update, context) is None
    assert entreno._SESIONES not in context.user_data


def test_mapa_de_sesiones_con_tipo_inesperado_se_reinicia():
    context = make_fake_context()
    context.user_data[entreno._SESIONES] = []

    assert entreno._obtener_sesiones(context) == {}
    assert context.user_data[entreno._SESIONES] == {}
