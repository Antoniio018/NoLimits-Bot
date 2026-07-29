import asyncio
import importlib
import json
import os
import sys
import tempfile
import types
import unittest


class FakeInlineKeyboardButton:
    def __init__(self, text, callback_data=None):
        self.text = text
        self.callback_data = callback_data


class FakeInlineKeyboardMarkup:
    def __init__(self, inline_keyboard):
        self.inline_keyboard = inline_keyboard


class FakeKeyboardButton:
    def __init__(self, text):
        self.text = text


class FakeReplyKeyboardMarkup:
    def __init__(self, keyboard, resize_keyboard=True, one_time_keyboard=False, is_persistent=True):
        self.keyboard = keyboard
        self.resize_keyboard = resize_keyboard
        self.one_time_keyboard = one_time_keyboard
        self.is_persistent = is_persistent


class TestActualizarJson(unittest.TestCase):
    def test_actualizar_json_crea_carpeta_y_json(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                os.chdir(tmp_dir)
                main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
                main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")

                total = main.actualizar_json()

                self.assertEqual(total, (0, False))
                self.assertTrue(os.path.isdir(main.RUTA_CARPETA_PDF))
                with open(main.RUTA_JSON, "r", encoding="utf-8") as handle:
                    self.assertEqual(json.load(handle), [])

                os.chdir(original_cwd)
        finally:
            os.chdir(original_cwd)

    def test_actualizar_json_conserva_descripciones_al_reconstruir_indice(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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

        with tempfile.TemporaryDirectory() as tmp_dir:
            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")
            os.makedirs(main.RUTA_CARPETA_PDF, exist_ok=True)

            pdf_path = os.path.join(main.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf")
            with open(pdf_path, "wb") as handle:
                handle.write(b"pdf")

            pdf_mtime = os.path.getmtime(pdf_path)
            main._guardar_indice_sync(
                [
                    {
                        "archivo": pdf_path,
                        "tipo": "carrera",
                        "subtipo": "series",
                        "nombre": "prueba",
                        "descripcion": "Descripción guardada",
                        "tags": ["Descripción guardada"],
                        "mtime": pdf_mtime,
                    }
                ]
            )

            total, cambiado = main.actualizar_json()

            self.assertEqual(total, 1)
            self.assertFalse(cambiado)

            with open(main.RUTA_JSON, "r", encoding="utf-8") as handle:
                datos = json.load(handle)

            self.assertEqual(len(datos), 1)
            self.assertIn("tags", datos[0])
            self.assertIn("mtime", datos[0])
            self.assertEqual(datos[0]["descripcion"], "Descripción guardada")

    def test_cmd_actualizar_explica_cuando_y_como_usarlo(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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

        class FakeMessage:
            def __init__(self):
                self.texts = []
                self.chat_id = 1

            async def reply_text(self, text):
                self.texts.append(text)

        class FakeUser:
            id = 123456789

        class FakeUpdate:
            def __init__(self):
                self.effective_user = FakeUser()
                self.effective_message = FakeMessage()
                self.message = self.effective_message

        main.USUARIOS_AUTORIZADOS = [123456789]
        main.USUARIOS_ADMIN = [123456789]

        update = FakeUpdate()
        with tempfile.TemporaryDirectory() as tmp_dir:
            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")
            os.makedirs(main.RUTA_CARPETA_PDF, exist_ok=True)
            asyncio.run(main.cmd_actualizar(update, None))

        self.assertTrue(update.message.texts)
        self.assertIn("/actualizar", update.message.texts[0])
        self.assertIn("Entrenamientos_PDF", update.message.texts[0])
        self.assertIn("/buscar", update.message.texts[0])

    def test_cmd_buscar_con_palabra_muestra_resultados_para_elegir(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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

        class FakeMessage:
            def __init__(self):
                self.texts = []
                self.reply_markup = None
                self.chat_id = 1

            async def reply_text(self, text, reply_markup=None):
                self.texts.append(text)
                self.reply_markup = reply_markup

        class FakeUser:
            id = 123456789

        class FakeChat:
            id = 1

        class FakeUpdate:
            def __init__(self):
                self.effective_user = FakeUser()
                self.effective_chat = FakeChat()
                self.effective_message = FakeMessage()
                self.message = self.effective_message

        with tempfile.TemporaryDirectory() as tmp_dir:
            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")
            os.makedirs(main.RUTA_CARPETA_PDF, exist_ok=True)

            main._guardar_indice_sync(
                [
                    {
                        "archivo": os.path.join(main.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf"),
                        "tipo": "carrera",
                        "subtipo": "series",
                        "descripcion": "Prueba",
                    }
                ]
            )
            main.USUARIOS_AUTORIZADOS = [123456789]
            main.USUARIOS_ADMIN = []

            update = FakeUpdate()
            context = types.SimpleNamespace(
                bot=types.SimpleNamespace(send_document=lambda **kwargs: None),
                args=["series"],
                user_data={},
            )

            asyncio.run(main.cmd_buscar(update, context))

            self.assertTrue(update.message.texts)
            self.assertIn("Selecciona", update.message.texts[0])
            self.assertIsNotNone(update.message.reply_markup)

    def test_cmd_start_muestra_teclado_persistente(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
        fake_telegram.ReplyKeyboardMarkup = FakeReplyKeyboardMarkup
        fake_telegram.KeyboardButton = FakeKeyboardButton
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

        class FakeMessage:
            def __init__(self):
                self.texts = []
                self.reply_markup = None
                self.chat_id = 1

            async def reply_text(self, text, reply_markup=None):
                self.texts.append(text)
                self.reply_markup = reply_markup

        class FakeUser:
            id = 123456789

        class FakeUpdate:
            def __init__(self):
                self.effective_user = FakeUser()
                self.effective_message = FakeMessage()
                self.message = self.effective_message

        main.USUARIOS_AUTORIZADOS = [123456789]
        main.USUARIOS_ADMIN = []

        update = FakeUpdate()
        asyncio.run(main.cmd_start(update, None))

        self.assertTrue(update.message.reply_markup is not None)
        self.assertTrue(update.message.reply_markup.is_persistent)
        self.assertEqual(update.message.reply_markup.keyboard[0][0].text, "🔍 Buscar entrenamiento")

    def test_subtipo_muestra_botones_para_elegir_un_entrenamiento(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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

        class FakeMessage:
            def __init__(self):
                self.texts = []
                self.reply_markup = None
                self.chat_id = 1

            async def edit_message_text(self, text, reply_markup=None):
                self.texts.append(text)
                self.reply_markup = reply_markup

        class FakeQuery:
            def __init__(self, data):
                self.data = data
                self.message = FakeMessage()
                self.answered = False

            async def answer(self, *args, **kwargs):
                self.answered = True

            async def edit_message_text(self, text, reply_markup=None):
                await self.message.edit_message_text(text, reply_markup=reply_markup)

        class FakeUser:
            id = 123456789

        class FakeUpdate:
            def __init__(self):
                self.effective_user = FakeUser()
                self.callback_query = FakeQuery("subtipo::carrera::series")

        with tempfile.TemporaryDirectory() as tmp_dir:
            archivo = os.path.join(tmp_dir, "carrera_series_prueba.pdf")
            with open(archivo, "w", encoding="utf-8") as handle:
                handle.write("pdf")

            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")
            os.makedirs(main.RUTA_CARPETA_PDF, exist_ok=True)
            os.makedirs(tmp_dir, exist_ok=True)

            main._guardar_indice_sync(
                [
                    {
                        "archivo": os.path.join(main.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf"),
                        "tipo": "carrera",
                        "subtipo": "series",
                        "descripcion": "Prueba",
                    }
                ]
            )
            main.USUARIOS_AUTORIZADOS = [123456789]
            main.USUARIOS_ADMIN = []

            update = FakeUpdate()
            class FakeBot:
                async def send_document(self, **kwargs):
                    return None

                async def send_message(self, **kwargs):
                    return None

            context = types.SimpleNamespace(bot=FakeBot(), user_data={})

            asyncio.run(main.on_callback(update, context))

            self.assertTrue(update.callback_query.answered)
            self.assertTrue(update.callback_query.message.texts)
            self.assertIn("Selecciona", update.callback_query.message.texts[0])
            self.assertIsNotNone(update.callback_query.message.reply_markup)

    def test_seleccionar_entrenamiento_pide_confirmacion_y_no_envia_pdf_inmediatamente(self):
        fake_telegram = types.ModuleType("telegram")
        fake_telegram.InlineKeyboardButton = FakeInlineKeyboardButton
        fake_telegram.InlineKeyboardMarkup = FakeInlineKeyboardMarkup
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

        class FakeMessage:
            def __init__(self):
                self.texts = []
                self.reply_markup = None
                self.chat_id = 1

            async def edit_message_text(self, text, reply_markup=None):
                self.texts.append(text)
                self.reply_markup = reply_markup

        class FakeQuery:
            def __init__(self, data):
                self.data = data
                self.message = FakeMessage()
                self.answered = False

            async def answer(self, *args, **kwargs):
                self.answered = True

            async def edit_message_text(self, text, reply_markup=None):
                await self.message.edit_message_text(text, reply_markup=reply_markup)

        class FakeUser:
            id = 123456789

        class FakeUpdate:
            def __init__(self):
                self.effective_user = FakeUser()
                self.callback_query = FakeQuery("entrenamiento_lista::0")

        with tempfile.TemporaryDirectory() as tmp_dir:
            main.RUTA_CARPETA_PDF = os.path.join(tmp_dir, "Entrenamientos_PDF")
            main.RUTA_JSON = os.path.join(tmp_dir, "datos.json")
            os.makedirs(main.RUTA_CARPETA_PDF, exist_ok=True)

            archivo = os.path.join(main.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf")
            with open(archivo, "w", encoding="utf-8") as handle:
                handle.write("pdf")

            main._guardar_indice_sync(
                [
                    {
                        "archivo": archivo,
                        "tipo": "carrera",
                        "subtipo": "series",
                        "descripcion": "Prueba",
                    }
                ]
            )
            main.USUARIOS_AUTORIZADOS = [123456789]
            main.USUARIOS_ADMIN = []

            update = FakeUpdate()

            class FakeBot:
                def __init__(self):
                    self.sent_documents = []
                    self.sent_photos = []

                async def send_document(self, **kwargs):
                    self.sent_documents.append(kwargs)

                async def send_message(self, **kwargs):
                    return None

                async def send_photo(self, **kwargs):
                    self.sent_photos.append(kwargs)

            context = types.SimpleNamespace(
                bot=FakeBot(),
                user_data={"entrenamiento_lista": [archivo]},
            )

            asyncio.run(main.on_callback(update, context))

            self.assertTrue(update.callback_query.answered)
            self.assertTrue(update.callback_query.message.texts)
            self.assertIn("¿Quieres", update.callback_query.message.texts[0])
            self.assertIsNotNone(update.callback_query.message.reply_markup)
            self.assertEqual(update.callback_query.message.reply_markup.inline_keyboard[0][0].text, "Sí, enviar PDF")
            self.assertEqual(update.callback_query.message.reply_markup.inline_keyboard[0][1].text, "No")
            self.assertEqual(context.bot.sent_documents, [])


if __name__ == "__main__":
    unittest.main()
