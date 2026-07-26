import importlib
import json
import os
import sys
import tempfile
import types
import unittest


class TestActualizarJson(unittest.TestCase):
    def test_actualizar_json_crea_carpeta_y_json(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = object
        fake_telegram.InlineKeyboardMarkup = object
        fake_telegram.Update = object

        fake_telegram_ext = types.ModuleType("telegram.ext")

        class FakeApplication:
            @staticmethod
            def builder():
                return types.SimpleNamespace(token=lambda *_args, **_kwargs: None)

        class FakeCommandHandler:
            def __init__(self, *args, **kwargs):
                pass

        class FakeCallbackQueryHandler:
            def __init__(self, *args, **kwargs):
                pass

        fake_telegram_ext.Application = FakeApplication
        fake_telegram_ext.CommandHandler = FakeCommandHandler
        fake_telegram_ext.CallbackQueryHandler = FakeCallbackQueryHandler
        fake_telegram_ext.ContextTypes = types.SimpleNamespace(DEFAULT_TYPE=object)

        sys.modules.setdefault("telegram", fake_telegram)
        sys.modules.setdefault("telegram.ext", fake_telegram_ext)

        sys.modules.pop("main", None)
        import main

        original_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp_dir:
            os.chdir(tmp_dir)
            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")

            total = main.actualizar_json()

            self.assertEqual(total, 0)
            self.assertTrue(os.path.isdir(main.RUTA_CARPETA_PDF))
            with open(main.RUTA_JSON, "r", encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), [])

            os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main()
