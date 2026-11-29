from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ConversationHandler, MessageHandler

from src.bot import registrar_handlers


def test_bot_registra_solo_comandos_de_generacion_y_admin():
    app = Application.builder().token("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi").build()

    registrar_handlers(app)

    handlers = app.handlers[0]
    comandos = set()
    for handler in handlers:
        if isinstance(handler, CommandHandler):
            comandos.update(handler.commands)
        elif isinstance(handler, ConversationHandler):
            for entrada in handler.entry_points:
                if isinstance(entrada, CommandHandler):
                    comandos.update(entrada.commands)

    assert comandos == {"start", "help", "entreno", "admin"}
    nombres = {h.name for h in handlers if isinstance(h, ConversationHandler)}
    assert {"admin", "entreno"} <= nombres
    assert not any(isinstance(handler, CallbackQueryHandler) for handler in handlers)
    assert sum(isinstance(handler, MessageHandler) for handler in handlers) == 1
