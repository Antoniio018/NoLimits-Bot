import pickle
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from src import bot as bot_module
from src import config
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


def test_campo_load_nuevo_es_compatible_con_sesiones_existentes():
    ejercicio_antiguo = Exercise(name="sentadilla", sets="4", reps="8")

    assert ejercicio_antiguo.load is None
    assert entreno._sesion_valida(_sesion())


def test_ejercicio_persistido_sin_campos_superserie_conserva_compatibilidad():
    ejercicio_antiguo = Exercise.__new__(Exercise)
    ejercicio_antiguo.__dict__.update({"name": "sentadilla", "sets": "4", "reps": "8"})
    restaurado = pickle.loads(pickle.dumps(ejercicio_antiguo))

    assert restaurado.superset is None
    assert restaurado.superset_order is None
    assert "sentadilla" in restaurado.to_telegram_line()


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


def test_cuarentena_pickle_corrupto(tmp_path, monkeypatch):
    ruta = tmp_path / "bot_data.pickle"
    ruta.write_bytes(b"no es un pickle")
    monkeypatch.setattr(config, "RUTA_PERSISTENCIA", str(ruta))

    bot_module._cuarentenar_persistencia_corrupt(RuntimeError("pickle roto"))

    assert not ruta.exists()
    assert len(list(tmp_path.glob("bot_data.pickle.corrupt-*"))) == 1


def test_construir_app_usa_persistencia_con_escrituras_periodicas(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TOKEN", "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    monkeypatch.setattr(config, "RUTA_PERSISTENCIA", str(tmp_path / "bot_data.pickle"))

    app = bot_module.construir_app()

    assert app.persistence.on_flush is False


@pytest.mark.asyncio
async def test_arrancar_app_cuarentena_pickle_y_reintenta(tmp_path, monkeypatch):
    ruta_pickle = tmp_path / "bot_data.pickle"
    ruta_pickle.write_bytes(b"no es un pickle")
    monkeypatch.setattr(config, "TOKEN", "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    monkeypatch.setattr(config, "RUTA_PERSISTENCIA", str(ruta_pickle))
    monkeypatch.setattr(config, "RUTA_DATA", str(tmp_path))
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "RUTA_LATIDO", str(tmp_path / "heartbeat"))
    monkeypatch.setattr(config, "configurar_logging", lambda: None)
    monkeypatch.setattr(config, "validar_configuracion", lambda: None)
    monkeypatch.setattr(bot_module, "verificar_escritura_datos", lambda: None)
    monkeypatch.setattr(bot_module, "verificar_escritura_assets", lambda: None)
    monkeypatch.setattr(bot_module, "escribir_latido", lambda: None)
    monkeypatch.setattr(bot_module, "eliminar_latido", lambda: None)

    app_roto = SimpleNamespace(initialize=AsyncMock(side_effect=TypeError("pickle roto")))
    app_sano = SimpleNamespace(
        initialize=AsyncMock(),
        bot=SimpleNamespace(delete_webhook=AsyncMock()),
        start=AsyncMock(),
        stop=AsyncMock(),
        shutdown=AsyncMock(),
        updater=SimpleNamespace(start_polling=AsyncMock(), stop=AsyncMock()),
        job_queue=SimpleNamespace(run_repeating=Mock()),
    )
    apps = iter([app_roto, app_sano])
    monkeypatch.setattr(bot_module, "construir_app", lambda: next(apps))
    configurar_menu = AsyncMock()
    monkeypatch.setattr(bot_module, "configurar_menu_comandos", configurar_menu)

    class EventoInmediato:
        def set(self):
            return None

        async def wait(self):
            return None

    monkeypatch.setattr(
        bot_module,
        "asyncio",
        SimpleNamespace(
            Event=EventoInmediato,
            get_running_loop=lambda: SimpleNamespace(add_signal_handler=lambda *_: None),
        ),
    )

    await bot_module.arrancar_app()

    assert not ruta_pickle.exists()
    assert len(list(tmp_path.glob("bot_data.pickle.corrupt-*"))) == 1
    configurar_menu.assert_awaited_once_with(app_sano)


@pytest.mark.asyncio
async def test_arrancar_app_ciclo_normal_registra_heartbeat_y_apaga(tmp_path, monkeypatch):
    ruta_pickle = tmp_path / "bot_data.pickle"
    monkeypatch.setattr(config, "TOKEN", "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    monkeypatch.setattr(config, "RUTA_PERSISTENCIA", str(ruta_pickle))
    monkeypatch.setattr(config, "RUTA_DATA", str(tmp_path))
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "RUTA_LATIDO", str(tmp_path / "heartbeat"))
    monkeypatch.setattr(config, "configurar_logging", lambda: None)
    monkeypatch.setattr(config, "validar_configuracion", lambda: None)
    monkeypatch.setattr(bot_module, "verificar_escritura_datos", lambda: None)
    monkeypatch.setattr(bot_module, "verificar_escritura_assets", lambda: None)

    app = SimpleNamespace(
        initialize=AsyncMock(),
        bot=SimpleNamespace(delete_webhook=AsyncMock()),
        start=AsyncMock(),
        stop=AsyncMock(),
        shutdown=AsyncMock(),
        updater=SimpleNamespace(start_polling=AsyncMock(), stop=AsyncMock()),
        job_queue=SimpleNamespace(run_repeating=Mock()),
    )
    monkeypatch.setattr(bot_module, "construir_app", lambda: app)
    monkeypatch.setattr(bot_module, "configurar_menu_comandos", AsyncMock())

    class EventoInmediato:
        def set(self):
            return None

        async def wait(self):
            return None

    monkeypatch.setattr(
        bot_module,
        "asyncio",
        SimpleNamespace(
            Event=EventoInmediato,
            get_running_loop=lambda: SimpleNamespace(add_signal_handler=lambda *_: None),
        ),
    )

    await bot_module.arrancar_app()

    app.initialize.assert_awaited_once()
    app.start.assert_awaited_once()
    app.updater.start_polling.assert_awaited_once_with(drop_pending_updates=True)
    app.updater.stop.assert_awaited_once()
    app.stop.assert_awaited_once()
    app.shutdown.assert_awaited_once()
    assert not (tmp_path / "heartbeat").exists()
