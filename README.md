# NoLimitsBot

Bot de Telegram centrado en **generar entrenamientos** a partir del nombre de un ejercicio o de una indicación libre, con texto estructurado y ficha visual generada con Pillow. Incluye un **panel de administración** restringido a `USUARIOS_ADMIN`. El proyecto ya no depende de PDFs ni de índices de entrenamientos.

<!-- STATUS:START -->
## Estado actual del bot

> Bloque generado desde el código y `scripts/status_manifest.toml`. No editar manualmente.

### Resumen por área

| Área | Archivos | Hechos | Parciales | Pendientes |
|---|---:|---:|---:|---:|
| Aplicación | 6 | 35 | 0 | 0 |
| Handlers | 4 | 61 | 1 | 0 |
| Servicios | 6 | 108 | 0 | 0 |
| Modelos | 2 | 9 | 0 | 0 |
| Utils | 4 | 13 | 0 | 0 |
| Tests | 22 | 285 | 0 | 0 |
| Infraestructura | 13 | 8 | 0 | 0 |
| Documentación | 1 | 0 | 0 | 0 |

### Hitos completados

- JobQueue y timeouts de 300 s en /admin y /entreno.
- Bot limitado a chats privados con autorización por ID.
- Error global, reintentos Telegram y helpers safe_answer y safe_edit.
- Heartbeat local, healthcheck Docker y apagado que limpia el latido.
- Paginación, asyncio.to_thread y límites de texto, botones y nombres.
- Escritura atómica, filelock y regeneración segura de imágenes.
- Validación de configuración y comprobación de directorios escribibles.
- Límites de prompt, bloques y ejercicios en /entreno antes de renderizar.
- Modo ai explícito como solo caché y paleta leída desde config validado.
- Placeholders aislados, imágenes reales archivadas y parser de unidades y pesos pegados.
- Ficha final enviada como foto y como PNG sin pérdida, paginada en PNG legibles.
- Coincidencias aproximadas visibles en preview y confirmación explícita.
- Carga directa de imágenes reales desde Telegram en el panel admin.
- Proveedor AI OpenAI-compatible configurable con caché local y respuestas PNG/base64/URL.
- Suite actual: 323 passed, 7 warnings informativos de PTB.

### Mapa por archivo

| Archivo | Área | Rol | Símbolos | Estado | Pendientes |
|---|---|---|---:|---|---:|
| `main.py` | Aplicación | Entry point que delega en src.bot y propaga el código de salida | 0 | [x] Hecho | 0 |
| `src/__init__.py` | Aplicación | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/bot.py` | Aplicación | Bootstrap, registro de handlers, heartbeat y apagado | 11 | [x] Hecho | 0 |
| `src/club_palette.py` | Aplicación | Paletas HEX y estilo visual del club | 13 | [x] Hecho | 0 |
| `src/config.py` | Aplicación | Variables de entorno, rutas, validación y logging | 9 | [x] Hecho | 0 |
| `src/health.py` | Aplicación | Healthcheck local basado en el heartbeat | 2 | [x] Hecho | 0 |
| `src/handlers/__init__.py` | Handlers | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/handlers/admin.py` | Handlers | Panel de administración, estado, listado y regeneración | 24 | [x] Hecho | 0 |
| `src/handlers/entreno.py` | Handlers | Flujo de generación, corrección y envío de entrenamientos | 34 | [x] Hecho | 1 |
| `src/handlers/start.py` | Handlers | Comandos start y help y botones del teclado principal | 4 | [x] Hecho | 0 |
| `src/services/__init__.py` | Servicios | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/services/image_provider.py` | Servicios | Resolución de imágenes, caché plana, fuzzy, locks y proveedores | 58 | [x] Hecho | 0 |
| `src/services/workout_images.py` | Servicios | Asignación de imágenes y alternativas a ejercicios | 14 | [x] Hecho | 0 |
| `src/services/workout_parser.py` | Servicios | Parseo del prompt en modelo Workout | 11 | [x] Hecho | 0 |
| `src/services/workout_renderer.py` | Servicios | Renderizado Pillow de previews y fichas finales | 16 | [x] Hecho | 0 |
| `src/services/workout_templates.py` | Servicios | Carga validada, caché y búsqueda de plantillas de entrenamiento | 9 | [x] Hecho | 0 |
| `src/models/__init__.py` | Modelos | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/models/workout.py` | Modelos | Modelos de ejercicio, bloque y entrenamiento | 9 | [x] Hecho | 0 |
| `src/utils/__init__.py` | Utils | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/utils/auth.py` | Utils | Autorización de usuarios y administradores | 5 | [x] Hecho | 0 |
| `src/utils/fonts.py` | Utils | Carga centralizada y cacheada de fuentes para Pillow | 1 | [x] Hecho | 0 |
| `src/utils/telegram.py` | Utils | Reintentos Telegram, teclados, menú y respuestas seguras | 7 | [x] Hecho | 0 |
| `tests/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/conftest.py` | Tests | Fábricas y fixtures compartidas de Telegram | 8 | [x] Hecho | 0 |
| `tests/test_bot.py` | Tests | Tests de handlers, escritura, heartbeat, errores y códigos de salida | 15 | [x] Hecho | 0 |
| `tests/test_config.py` | Tests | Tests de validación de configuración y logging | 16 | [x] Hecho | 0 |
| `tests/test_handlers/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_handlers/test_admin.py` | Tests | Tests del panel de administración | 26 | [x] Hecho | 0 |
| `tests/test_handlers/test_entreno.py` | Tests | Tests del flujo de entrenamientos | 38 | [x] Hecho | 0 |
| `tests/test_handlers/test_start_help.py` | Tests | Tests de start, help y teclado principal | 5 | [x] Hecho | 0 |
| `tests/test_health.py` | Tests | Tests del healthcheck | 5 | [x] Hecho | 0 |
| `tests/test_readme_status.py` | Tests | Tests de coherencia del bloque de estado del README | 3 | [x] Hecho | 0 |
| `tests/test_services/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_services/test_image_provider.py` | Tests | Tests de caché, fuzzy, locks y regeneración de imágenes | 29 | [x] Hecho | 0 |
| `tests/test_services/test_workout_images.py` | Tests | Tests de asignación y alternativas de imágenes | 12 | [x] Hecho | 0 |
| `tests/test_services/test_workout_parser.py` | Tests | Tests del parseo de prompts | 36 | [x] Hecho | 0 |
| `tests/test_services/test_workout_parser_anexo_b.py` | Tests | Batería completa de casos del Anexo B para el parser | 40 | [x] Hecho | 0 |
| `tests/test_services/test_workout_renderer.py` | Tests | Tests del renderizado de imágenes | 11 | [x] Hecho | 0 |
| `tests/test_services/test_workout_templates.py` | Tests | Tests de validación y caché de plantillas TOML | 13 | [x] Hecho | 0 |
| `tests/test_sesiones.py` | Tests | Tests de validación y recuperación de sesiones de /entreno | 5 | [x] Hecho | 0 |
| `tests/test_utils/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_utils/test_auth.py` | Tests | Tests de autorización real | 6 | [x] Hecho | 0 |
| `tests/test_utils/test_fonts.py` | Tests | Tests de carga cacheada y fuente empaquetada | 2 | [x] Hecho | 0 |
| `tests/test_utils/test_telegram_retry.py` | Tests | Tests de reintentos y helpers seguros de Telegram | 15 | [x] Hecho | 0 |
| `.dockerignore` | Infraestructura | Exclusiones del contexto Docker | 0 | [x] Hecho | 0 |
| `.env.example` | Infraestructura | Plantilla de variables de entorno | 0 | [x] Hecho | 0 |
| `.gitattributes` | Infraestructura | Normalización de finales de línea y reglas binarias | 0 | [x] Hecho | 0 |
| `.github/workflows/ci.yml` | Infraestructura | Workflow unificado de calidad, tests y publicación de la imagen Docker | 0 | [x] Hecho | 0 |
| `.gitignore` | Infraestructura | Exclusiones de Git | 0 | [x] Hecho | 0 |
| `Dockerfile` | Infraestructura | Imagen Python 3.13-slim con usuario uid 1000 y healthcheck | 0 | [x] Hecho | 0 |
| `docker-compose.nas.yml` | Infraestructura | Orquestación para NAS UGREEN con imagen GHCR | 0 | [x] Hecho | 0 |
| `docker-compose.yml` | Infraestructura | Orquestación local con volumen de datos y healthcheck | 0 | [x] Hecho | 0 |
| `docker-entrypoint.sh` | Infraestructura | Ajusta propietario de data y baja privilegios | 0 | [x] Hecho | 0 |
| `pyproject.toml` | Infraestructura | Metadatos, dependencias y extras de desarrollo | 0 | [x] Hecho | 0 |
| `requirements.txt` | Infraestructura | Dependencias de ejecución fijadas | 0 | [x] Hecho | 0 |
| `scripts/generate_readme_status.py` | Infraestructura | Generador del bloque de estado del README | 8 | [x] Hecho | 0 |
| `scripts/status_manifest.toml` | Infraestructura | Fuente curada de estados, roles, hitos y pendientes | 0 | [x] Hecho | 0 |
| `README.md` | Documentación | Documentación de uso, configuración, despliegue y estado generado | 0 | [x] Hecho | 0 |

### Detalle por archivo y función

### Aplicación

#### `main.py`

Rol: Entry point que delega en src.bot y propaga el código de salida

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/bot.py`

Rol: Bootstrap, registro de handlers, heartbeat y apagado

Estado: [x] Hecho

- [x] Hecho `registrar_handlers()` — Registra comandos, conversaciones y callbacks huérfanos de entreno y admin.
- [x] Hecho `_verificar_directorio_escribible()` — Comprueba escritura con archivo temporal y error legible.
- [x] Hecho `verificar_escritura_datos()` — Valida data antes del arranque.
- [x] Hecho `verificar_escritura_assets()` — Valida la carpeta de imágenes solo en modo mock.
- [x] Hecho `construir_app()` — Construye la Application sin persistencia; las sesiones viven en memoria.
- [x] Hecho `escribir_latido()` — Escribe data/heartbeat para el healthcheck.
- [x] Hecho `eliminar_latido()` — Borra el heartbeat al apagar.
- [x] Hecho `actualizar_latido()` — Job que refresca el heartbeat cada 60 s.
- [x] Hecho `manejar_error()` — Error global con logging y aviso al usuario.
- [x] Hecho `arrancar_app()` — Arranca la aplicación, registra heartbeat y gestiona señales y apagado.
- [x] Hecho `main()` — Devuelve 0 o 1 y captura KeyboardInterrupt.

#### `src/club_palette.py`

Rol: Paletas HEX y estilo visual del club

Estado: [x] Hecho

- [x] Hecho `hex_to_rgb()` — Convierte HEX a tupla RGB.
- [x] Hecho `ClubPalette` — Define los colores HEX de la paleta.
- [x] Hecho `ClubPalette.background_rgb()` — Expone el color de fondo en RGB.
- [x] Hecho `ClubPalette.primary_rgb()` — Expone el color primario en RGB.
- [x] Hecho `ClubPalette.secondary_rgb()` — Expone el color secundario en RGB.
- [x] Hecho `ClubPalette.text_primary_rgb()` — Expone el texto principal en RGB.
- [x] Hecho `ClubPalette.text_secondary_rgb()` — Expone el texto secundario en RGB.
- [x] Hecho `ClubPalette.text_on_primary_rgb()` — Expone el texto sobre primario en RGB.
- [x] Hecho `ClubPalette.border_rgb()` — Expone el borde en RGB.
- [x] Hecho `ClubPalette.surface_rgb()` — Expone la superficie en RGB.
- [x] Hecho `ClubPalette.warning_rgb()` — Expone el color de aviso en RGB.
- [x] Hecho `ClubStyle` — Define estilos visuales derivados de la paleta.
- [x] Hecho `get_palette()` — Resuelve la paleta desde config.CLUB_PALETTE validado.

#### `src/config.py`

Rol: Variables de entorno, rutas, validación y logging

Estado: [x] Hecho

- [x] Hecho `_parsear_ids()` — Factoriza el parseo de IDs desde variables de entorno.
- [x] Hecho `_OcultarTokenFilter` — Filtro de logging que enmascara el token del bot.
- [x] Hecho `_OcultarTokenFilter.__init__()` — Guarda el token a ocultar en los registros.
- [x] Hecho `_OcultarTokenFilter.filter()` — Sustituye el token por *** en mensajes y argumentos.
- [x] Hecho `_OcultarTokenFormatter` — Formatter de logging que enmascara el token también en tracebacks.
- [x] Hecho `_OcultarTokenFormatter.__init__()` — Guarda el token a ocultar en el texto formateado.
- [x] Hecho `_OcultarTokenFormatter.format()` — Sustituye el token por *** en mensaje y traceback.
- [x] Hecho `validar_configuracion()` — Valida listas, modos, umbral, paleta y avisa de ai sin integrar.
- [x] Hecho `configurar_logging()` — Configura StreamHandler y FileHandler tolerante.

#### `src/health.py`

Rol: Healthcheck local basado en el heartbeat

Estado: [x] Hecho

- [x] Hecho `latido_vigente()` — Comprueba existencia y antigüedad del heartbeat.
- [x] Hecho `main()` — Devuelve 0 o 1 para Docker.

### Handlers

#### `src/handlers/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/handlers/admin.py`

Rol: Panel de administración, estado, listado y regeneración

Estado: [x] Hecho

- [x] Hecho `_teclado_admin()` — Construye el teclado del panel con listado y pendientes.
- [x] Hecho `_teclado_confirmar_regenerar()` — Pide confirmación antes de archivar una imagen real.
- [x] Hecho `_ruta_relativa()` — Convierte rutas absolutas a relativas para mostrar.
- [x] Hecho `_nombre_para_lista()` — Recorta nombres de lista a 80 caracteres.
- [x] Hecho `_pagina_de()` — Parsea el índice de paginación del callback.
- [x] Hecho `_teclado_lista()` — Construye paginación de 30 imágenes.
- [x] Hecho `_imagenes_en_cache()` — Lista imágenes en caché fuera del bucle de eventos.
- [x] Hecho `cmd_admin()` — Abre el panel para administradores.
- [x] Hecho `callback_admin_caducado()` — Responde callbacks huérfanos del panel tras reiniciar el bot.
- [x] Hecho `admin_estado()` — Muestra estado sin secretos, modo, caché y pendientes.
- [x] Hecho `admin_listar()` — Lista imágenes paginadas con nombres recortados.
- [x] Hecho `admin_pendientes()` — Resume los ejercicios sin imagen real registrados.
- [x] Hecho `volver_menu_admin()` — Restaura el menú y está cubierto por tests.
- [x] Hecho `pedir_regenerar()` — Pide el nombre del ejercicio a regenerar.
- [x] Hecho `recibir_ejercicio()` — Valida longitud, regenera placeholders y pide confirmación para imágenes reales.
- [x] Hecho `confirmar_regenerar()` — Archiva una imagen real y genera su placeholder aislado.
- [x] Hecho `cancelar_regenerar()` — Cancela el reemplazo sin tocar la imagen real.
- [x] Hecho `pedir_subir_imagen()` — Inicia el flujo de carga de una imagen real.
- [x] Hecho `_nombre_archivo_desde_subida()` — Valida ejercicio o grupo__ejercicio.
- [x] Hecho `recibir_imagen_real()` — Descarga, valida y guarda fotos o documentos reales.
- [x] Hecho `cerrar_admin()` — Cierra la conversación y está cubierto por tests.
- [x] Hecho `cancelar_admin()` — Cancela desde texto y está cubierto por tests.
- [x] Hecho `timeout_admin()` — Cierra la conversación por inactividad.
- [x] Hecho `construir_conversacion_admin()` — MessageHandler privado y per_message=False explícito.

#### `src/handlers/entreno.py`

Rol: Flujo de generación, corrección y envío de entrenamientos

Estado: [x] Hecho

- [x] Hecho `_lock_envio()` — Devuelve un asyncio.Lock acotado por chat para confirmación y reintento.
- [x] Hecho `_chat_id()` — Obtiene el chat id de la actualización.
- [x] Hecho `_extraer_prompt()` — Obtiene el prompt del texto del mensaje, conservando saltos de línea y /entreno@bot.
- [x] Hecho `_sesion_valida()` — Valida versión y campos de la sesión persistida.
- [x] Hecho `_obtener_sesiones()` — Obtiene o reinicia el mapa de sesiones del usuario.
- [x] Hecho `_obtener_sesion()` — Descarta sesiones incompatibles y devuelve la activa.
- [x] Hecho `_limpiar_sesion()` — Elimina la sesión activa.
- [x] Hecho `_indice_de()` — Parsea índices de callback con prefijo.
- [x] Hecho `_etiqueta_boton()` — Recorta etiquetas de botón a 60 caracteres.
- [x] Hecho `_rechazar_callback()` — Rechaza callbacks de usuarios no autorizados.
- [x] Hecho `callback_entreno_caducado()` — Responde callbacks huérfanos tras reiniciar el bot.
- [~] Parcial `_editar_o_responder()` — Fallback implementado; falta test de fragmentación de texto.
- [x] Hecho `_teclado_confirmacion()` — Construye el teclado de confirmación según aproximadas y marcadores.
- [x] Hecho `_total_paginas()` — Calcula páginas de ejercicios.
- [x] Hecho `_teclado_ejercicios()` — Paginación de 8 ejercicios con etiquetas limitadas.
- [x] Hecho `_teclado_opciones()` — Opciones alternativas con etiquetas limitadas.
- [x] Hecho `_texto_ejercicios()` — Renderiza el texto de la lista de ejercicios.
- [x] Hecho `_texto_opciones()` — Renderiza opciones sin duplicar grupos ya presentes en el nombre del asset.
- [x] Hecho `_asignacion_objetivo()` — Resuelve la asignación objetivo de un callback.
- [x] Hecho `_enviar_preview()` — Envía la imagen de vista previa.
- [x] Hecho `cmd_entreno()` — Valida límites, genera el entrenamiento y guarda la sesión versionada con el progreso de envío.
- [x] Hecho `_montar_y_enviar()` — Compone y envía la ficha por páginas, omite las ya enviadas e informa del progreso ante un fallo.
- [x] Hecho `confirmar_entreno()` — Confirma la sesión y envía la ficha final.
- [x] Hecho `reintentar_envio()` — Reintenta el envío final conservando el progreso por páginas.
- [x] Hecho `pedir_corregir()` — Inicia el flujo de corrección.
- [x] Hecho `elegir_ejercicio()` — Selecciona el ejercicio a corregir.
- [x] Hecho `cambiar_pagina_ejercicios()` — Cambia la página de ejercicios.
- [x] Hecho `solicitar_busqueda()` — Pide el texto de búsqueda y está cubierto por tests.
- [x] Hecho `recibir_busqueda()` — Valida la longitud de la búsqueda y aplica alternativas.
- [x] Hecho `elegir_alternativa()` — Reemplaza el ejercicio por una alternativa y reinicia el progreso de envío.
- [x] Hecho `volver()` — Retrocede al listado o confirmación y está cubierto por tests.
- [x] Hecho `cancelar_entreno()` — Cancela la conversación y limpia la sesión.
- [x] Hecho `timeout_entreno()` — Cierra la conversación por inactividad.
- [x] Hecho `construir_conversacion_entreno()` — MessageHandler privado y per_message=False explícito.

#### `src/handlers/start.py`

Rol: Comandos start y help y botones del teclado principal

Estado: [x] Hecho

- [x] Hecho `_texto_acciones()` — Construye el texto de acciones disponibles.
- [x] Hecho `cmd_start()` — Muestra la bienvenida y el teclado principal.
- [x] Hecho `cmd_help()` — Muestra la ayuda.
- [x] Hecho `cmd_text_message()` — Reconoce botones y responde ante texto no reconocido.

### Servicios

#### `src/services/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/services/image_provider.py`

Rol: Resolución de imágenes, caché plana, fuzzy, locks y proveedores

Estado: [x] Hecho

- [x] Hecho `ImageProviderError` — Error específico del proveedor de imágenes.
- [x] Hecho `ImageResult` — Resultado de resolución de una imagen.
- [x] Hecho `ImageAsset` — Representa un PNG de la librería local.
- [x] Hecho `ImageMatch` — Representa un asset con su nivel de coincidencia.
- [x] Hecho `ExerciseImageProvider` — Protocolo del proveedor de imágenes.
- [x] Hecho `ExerciseImageProvider.get_image()` — Contrato para obtener una imagen por ejercicio.
- [x] Hecho `normalizar_slug()` — Normaliza texto a slug sin acentos.
- [x] Hecho `normalizar_nombre_asset()` — Normaliza el nombre de un asset.
- [x] Hecho `asset_filename()` — Genera el nombre canónico del PNG.
- [x] Hecho `_ensure_dirs()` — Asegura directorios de assets y locks.
- [x] Hecho `invalidar_indice_listado()` — Fuerza a reconstruir el índice de assets.
- [x] Hecho `_ruta_alias()` — Resuelve la ruta del archivo de alias.
- [x] Hecho `_cargar_alias()` — Carga alias con caché por mtime comprobado como mucho cada 5 s.
- [x] Hecho `_lock_for()` — Crea un FileLock por ejercicio.
- [x] Hecho `_atomic_save()` — Escritura atómica con marca opcional de placeholder.
- [x] Hecho `es_placeholder()` — Lee de forma segura el metadato club-placeholder.
- [x] Hecho `archivar_imagen()` — Mueve imágenes a .trash con marca de tiempo.
- [x] Hecho `_ruta_registro_sin_imagen()` — Resuelve la ruta del JSONL de ausencias.
- [x] Hecho `registrar_ejercicio_sin_imagen()` — Registra ausencias con lock y compacta el JSONL al superar el límite.
- [x] Hecho `_leer_registros_sin_imagen()` — Lee y tolera líneas corruptas del JSONL.
- [x] Hecho `_agrupar_registros()` — Agrupa ausencias por slug sumando veces, también de registros compactados.
- [x] Hecho `_ya_tiene_imagen()` — Indica si el ejercicio ya resuelve a imagen real exacta, alias o sufijo.
- [x] Hecho `_pendientes_sin_imagen()` — Devuelve las ausencias que aún no tienen imagen real.
- [x] Hecho `_compactar_registro()` — Reescribe el JSONL con una línea por ejercicio pendiente.
- [x] Hecho `resumen_ejercicios_sin_imagen()` — Agrupa ausencias pendientes por slug y oculta las que ya tienen imagen real.
- [x] Hecho `parse_stem()` — Separa grupo y ejercicio del nombre del archivo reutilizado por caché y asignaciones.
- [x] Hecho `_firma_directorio()` — Obtiene la firma usada para invalidar el índice.
- [x] Hecho `_escanear_directorio()` — Construye la lista de assets leyendo la raíz una sola vez.
- [x] Hecho `listar_imagenes()` — Lista PNG de la raíz e ignora entradas no archivo.
- [x] Hecho `_umbral_fuzzy()` — Lee el umbral de matching difuso.
- [x] Hecho `_dedupe()` — Elimina imágenes duplicadas.
- [x] Hecho `_extraer_grupo()` — Extrae un grupo aunque aparezca en cualquier posición.
- [x] Hecho `_singularizar()` — Normaliza plurales simples para scoring.
- [x] Hecho `_tokens()` — Tokeniza un slug.
- [x] Hecho `_tokens_con_alias()` — Aplica sinónimos y cachea los tokens por slug hasta que cambian los alias.
- [x] Hecho `_partes_consulta_compuesta()` — Separa alternativas unidas por y o por más.
- [x] Hecho `_score_keywords()` — Puntúa cobertura con penalización acotada por tokens extra.
- [x] Hecho `_score_fuzzy()` — Puntúa similitud difusa sin incluir el token de grupo.
- [x] Hecho `_puntuar()` — Combina cobertura, similitud difusa y penalización de grupo.
- [x] Hecho `_orden_por_cercania()` — Desempata por cobertura, tokens extra, grupo y orden estable.
- [x] Hecho `buscar_candidatos_imagen()` — Busca candidatos en la librería local.
- [x] Hecho `resolver_coincidencia_imagen()` — Resuelve imágenes directas o por partes de un nombre compuesto.
- [x] Hecho `resolver_ruta_imagen()` — Resuelve exacto, sufijo, keywords y fuzzy.
- [x] Hecho `_ruta_para_nuevo_asset()` — Calcula la ruta del nuevo PNG real.
- [x] Hecho `_ruta_placeholder()` — Calcula la ruta dentro de .placeholders.
- [x] Hecho `invalidar_cache_imagen()` — Archiva en .trash solo coincidencias exactas.
- [x] Hecho `regenerar_imagen()` — Rechaza imágenes reales y regenera solo placeholders.
- [x] Hecho `generate_mock_exercise_image()` — Genera un PNG mock con la paleta del club.
- [x] Hecho `LocalMockImageProvider` — Proveedor mock con placeholders aislados.
- [x] Hecho `LocalMockImageProvider.get_image()` — Devuelve caché real o un placeholder mock sin contaminar la raíz.
- [x] Hecho `CacheOnlyImageProvider` — Proveedor que solo usa la caché local.
- [x] Hecho `CacheOnlyImageProvider.get_image()` — Falla si no existe imagen en caché.
- [x] Hecho `_abrir_imagen_generada()` — Valida y convierte bytes generados a RGB.
- [x] Hecho `_descargar_respuesta_ai()` — Interpreta respuestas PNG, base64 o URL.
- [x] Hecho `ConfiguredAIImageProvider` — Proveedor ai compatible con APIs OpenAI de imágenes.
- [x] Hecho `ConfiguredAIImageProvider.get_image()` — Genera, valida y guarda una imagen AI en caché.
- [x] Hecho `get_image_provider()` — Selecciona el proveedor según configuración.
- [x] Hecho `resolve_exercise_image()` — Consulta siempre la caché local antes del proveedor.

#### `src/services/workout_images.py`

Rol: Asignación de imágenes y alternativas a ejercicios

Estado: [x] Hecho

- [x] Hecho `ExerciseImageAssignment` — Representa un ejercicio con su imagen asignada.
- [x] Hecho `ExerciseImageAssignment.sin_imagen_real()` — Indica si el ejercicio usará marcador o ninguna imagen.
- [x] Hecho `ExerciseImageAssignment.path()` — Propiedad de ruta de la imagen.
- [x] Hecho `ExerciseImageAssignment.group()` — Propiedad de grupo muscular.
- [x] Hecho `ExerciseImageAssignment.label()` — Muestra el nombre del asset sin repetir un grupo ya incluido.
- [x] Hecho `_asset_desde_ruta()` — Construye un ImageAsset desde una ruta.
- [x] Hecho `resolve_workout_images()` — Asigna imágenes a todos los ejercicios.
- [x] Hecho `_sin_actual()` — Filtra alternativas excluyendo la imagen actual.
- [x] Hecho `buscar_alternativas()` — Incluye alternativas de cada parte resuelta de un nombre compuesto.
- [x] Hecho `aplicar_reemplazo()` — Reemplaza una asignación de forma inmutable.
- [x] Hecho `rutas_confirmadas()` — Devuelve las rutas finales confirmadas.
- [x] Hecho `descripcion_coincidencia()` — Etiqueta legible del origen; distingue marcador, sin imagen y ai.
- [x] Hecho `aviso_sin_imagen_real()` — Aviso de confirmación con los ejercicios sin imagen real.
- [x] Hecho `formatear_resumen()` — Formatea el resumen de imágenes asignadas.

#### `src/services/workout_parser.py`

Rol: Parseo del prompt en modelo Workout

Estado: [x] Hecho

- [x] Hecho `_clean_line()` — Limpia una línea del prompt.
- [x] Hecho `_tiene_carga()` — Detecta cargas de ejercicio excluyendo cantidades de descanso.
- [x] Hecho `_split_por_y()` — Separa ejercicios por y solo cuando ambos lados tienen carga.
- [x] Hecho `_split_prompt()` — Divide el prompt por bloques.
- [x] Hecho `_normalize_token()` — Normaliza tokens de series, reps y descanso.
- [x] Hecho `_extract_exercise()` — Extrae un ejercicio de una línea.
- [x] Hecho `_looks_like_rest_only()` — Detecta líneas que solo indican descanso.
- [x] Hecho `_default_block_name()` — Genera un nombre por defecto para bloques.
- [x] Hecho `_promover_reps_iniciales()` — En bloques con rondas o formato, mueve el número inicial del nombre a reps.
- [x] Hecho `_extraer_titulo()` — Extrae un título personalizado solo al inicio del prompt.
- [x] Hecho `parse_workout_prompt()` — Convierte el prompt en un Workout; reconoce A1/A2, AMRAP/EMOM y rondas de bloque.

#### `src/services/workout_renderer.py`

Rol: Renderizado Pillow de previews y fichas finales

Estado: [x] Hecho

- [x] Hecho `_wrap_text()` — Ajusta texto al ancho disponible.
- [x] Hecho `_text_height()` — Calcula la altura del texto ajustado.
- [x] Hecho `_draw_wrapped()` — Dibuja texto ajustado en el canvas.
- [x] Hecho `_layout_cabecera()` — Comparte márgenes y posiciones de título, prompt y primer bloque.
- [x] Hecho `_logo_position()` — Calcula la posición del logo.
- [x] Hecho `_paste_logo()` — Inserta el logo y avisa si falta.
- [x] Hecho `render_assignment_preview()` — Genera la vista previa y resalta los ejercicios sin imagen real.
- [x] Hecho `_ancho_contenido()` — Ancho útil del contenido, descontando el espacio del logo.
- [x] Hecho `_MedidaBloque` — Alturas de cabecera y filas de un bloque.
- [x] Hecho `_Medidas` — Alturas medidas de una ficha completa.
- [x] Hecho `_Medidas.total()` — Altura total de contenido de la ficha.
- [x] Hecho `_medir_ficha()` — Mide cabecera, bloques, filas y notas con las fuentes del dibujo.
- [x] Hecho `render_workout_image()` — Renderiza fichas con límites y etiquetas de superserie.
- [x] Hecho `_paginar()` — Reparte ejercicios completos entre páginas según la altura máxima.
- [x] Hecho `_subfichas()` — Construye un Workout por página con las rutas de imagen reindexadas.
- [x] Hecho `render_workout_pages()` — Reparte la ficha por ejercicios completos, con título y logo en cada página.

#### `src/services/workout_templates.py`

Rol: Carga validada, caché y búsqueda de plantillas de entrenamiento

Estado: [x] Hecho

- [x] Hecho `BloquePlantilla` — Modelo inmutable de bloque de plantilla.
- [x] Hecho `Plantilla` — Modelo inmutable de plantilla de entrenamiento.
- [x] Hecho `_normalizar()` — Normaliza identificadores para validación y búsqueda.
- [x] Hecho `_texto_requerido()` — Valida campos de texto requeridos del TOML.
- [x] Hecho `_parsear_datos()` — Valida y convierte los datos TOML en modelos.
- [x] Hecho `cargar_plantillas()` — Carga y cachea las plantillas validadas por mtime.
- [x] Hecho `buscar_plantilla()` — Busca plantillas por ID, nombre o alias.
- [x] Hecho `aplicar_plantilla()` — Distribuye ejercicios y elimina bloques vacíos.
- [x] Hecho `extraer_prefijos_prompt()` — Extrae plantilla y título al inicio en cualquier orden.

### Modelos

#### `src/models/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/models/workout.py`

Rol: Modelos de ejercicio, bloque y entrenamiento

Estado: [x] Hecho

- [x] Hecho `exercise_key()` — Genera la clave estable bloque e índice.
- [x] Hecho `Exercise` — Modelo de ejercicio con datos opcionales de superserie.
- [x] Hecho `Exercise.summary_parts()` — Construye partes del resumen del ejercicio.
- [x] Hecho `Exercise.display_name()` — Añade la etiqueta A1/A2 al nombre si pertenece a una superserie.
- [x] Hecho `Exercise.to_telegram_line()` — Formatea una línea de Telegram con su etiqueta de superserie.
- [x] Hecho `WorkoutBlock` — Modelo de bloque de entrenamiento.
- [x] Hecho `WorkoutBlock.header()` — Etiqueta de cabecera con formato, límite y rondas.
- [x] Hecho `Workout` — Modelo de entrenamiento.
- [x] Hecho `Workout.to_telegram_text()` — Formatea el entrenamiento completo para Telegram.

### Utils

#### `src/utils/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/utils/auth.py`

Rol: Autorización de usuarios y administradores

Estado: [x] Hecho

- [x] Hecho `chat_privado()` — Comprueba que la actualización venga de un chat privado.
- [x] Hecho `usuario_autorizado()` — Comprueba chat privado y lista de autorizados.
- [x] Hecho `usuario_admin()` — Comprueba chat privado y lista de administradores.
- [x] Hecho `rechazar_si_no_autorizado()` — Rechaza y registra accesos no autorizados.
- [x] Hecho `rechazar_si_no_admin()` — Rechaza y registra accesos admin no autorizados.

#### `src/utils/fonts.py`

Rol: Carga centralizada y cacheada de fuentes para Pillow

Estado: [x] Hecho

- [x] Hecho `load_font()` — Busca la fuente empaquetada, configurada y del sistema con caché por tamaño.

#### `src/utils/telegram.py`

Rol: Reintentos Telegram, teclados, menú y respuestas seguras

Estado: [x] Hecho

- [x] Hecho `dividir_texto()` — Divide texto en fragmentos de 4000 caracteres.
- [x] Hecho `api_call_with_retry()` — Convierte RetryAfter con PTB_TIMEDELTA y reintenta sin avisos.
- [x] Hecho `safe_answer()` — Responde callbacks tolerando consultas caducadas.
- [x] Hecho `safe_edit()` — Ignora mensaje no modificado y cae a mensaje nuevo.
- [x] Hecho `construir_teclado_principal()` — Construye el teclado persistente.
- [x] Hecho `responder_con_teclado()` — Divide texto y envía con reintentos.
- [x] Hecho `configurar_menu_comandos()` — Configura comandos globales y por administrador.

### Tests

#### `tests/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/conftest.py`

Rol: Fábricas y fixtures compartidas de Telegram

Estado: [x] Hecho

- [x] Hecho `make_fake_user()` — Cubre make fake user.
- [x] Hecho `make_fake_message()` — Cubre make fake message.
- [x] Hecho `make_fake_update()` — Cubre make fake update.
- [x] Hecho `make_fake_query()` — Cubre make fake query.
- [x] Hecho `make_fake_context()` — Cubre make fake context.
- [x] Hecho `patch_auth()` — Cubre patch auth.
- [x] Hecho `patch_usuarios()` — Cubre patch usuarios.
- [x] Hecho `patch_registro_sin_imagen()` — Cubre patch registro sin imagen.

#### `tests/test_bot.py`

Rol: Tests de handlers, escritura, heartbeat, errores y códigos de salida

Estado: [x] Hecho

- [x] Hecho `test_bot_registra_solo_comandos_de_generacion_y_admin()` — Cubre bot registra solo comandos de generacion y admin.
- [x] Hecho `test_conversaciones_declaran_per_message_false()` — Cubre conversaciones declaran per message false.
- [x] Hecho `test_verificar_escritura_datos_falla_si_no_es_escribible()` — Cubre verificar escritura datos falla si no es escribible.
- [x] Hecho `test_verificar_escritura_assets_falla_si_no_es_escribible()` — Cubre verificar escritura assets falla si no es escribible.
- [x] Hecho `test_verificar_escritura_assets_se_omite_si_no_hay_generacion()` — Cubre verificar escritura assets se omite si no hay generacion.
- [x] Hecho `test_escribir_latido_crea_archivo()` — Cubre escribir latido crea archivo.
- [x] Hecho `test_manejar_error_avisa_al_usuario()` — Cubre manejar error avisa al usuario.
- [x] Hecho `test_manejar_error_responde_al_callback()` — Cubre manejar error responde al callback.
- [x] Hecho `test_eliminar_latido_borra_archivo()` — Cubre eliminar latido borra archivo.
- [x] Hecho `test_eliminar_latido_ignora_archivo_ausente()` — Cubre eliminar latido ignora archivo ausente.
- [x] Hecho `test_main_devuelve_cero_si_arranca_correctamente()` — Cubre main devuelve cero si arranca correctamente.
- [x] Hecho `test_main_devuelve_uno_si_falla_el_arranque()` — Cubre main devuelve uno si falla el arranque.
- [x] Hecho `test_main_devuelve_cero_si_interrumpen()` — Cubre main devuelve cero si interrumpen.
- [x] Hecho `test_construir_app_no_usa_persistencia()` — Cubre construir app no usa persistencia.
- [x] Hecho `test_arrancar_app_ciclo_normal_registra_heartbeat_y_apaga()` — Cubre arrancar app ciclo normal registra heartbeat y apaga.

#### `tests/test_config.py`

Rol: Tests de validación de configuración y logging

Estado: [x] Hecho

- [x] Hecho `_config_valida()` — Cubre  config valida.
- [x] Hecho `test_parsear_ids_factoriza_variables_y_rechaza_invalidos()` — Cubre parsear ids factoriza variables y rechaza invalidos.
- [x] Hecho `test_configuracion_valida_no_falla()` — Cubre configuracion valida no falla.
- [x] Hecho `test_configuracion_sin_usuarios_falla()` — Cubre configuracion sin usuarios falla.
- [x] Hecho `test_configuracion_con_modo_desconocido_falla()` — Cubre configuracion con modo desconocido falla.
- [x] Hecho `test_configuracion_con_umbral_fuera_de_rango_falla()` — Cubre configuracion con umbral fuera de rango falla.
- [x] Hecho `test_configuracion_con_paleta_desconocida_falla()` — Cubre configuracion con paleta desconocida falla.
- [x] Hecho `test_configuracion_ai_requiere_credenciales_sin_incluirlas()` — Cubre configuracion ai requiere credenciales sin incluirlas.
- [x] Hecho `test_palette_se_resuelve_desde_config_no_desde_entorno()` — Cubre palette se resuelve desde config no desde entorno.
- [x] Hecho `test_configurar_logging_tolera_directorio_de_logs_invalido()` — Cubre configurar logging tolera directorio de logs invalido.
- [x] Hecho `test_configurar_logging_silencia_httpx_y_httpcore()` — Cubre configurar logging silencia httpx y httpcore.
- [x] Hecho `test_filtro_oculta_token_en_mensaje_y_argumentos()` — Cubre filtro oculta token en mensaje y argumentos.
- [x] Hecho `test_filtro_no_rompe_mensajes_sin_token_o_con_placeholder()` — Cubre filtro no rompe mensajes sin token o con placeholder.
- [x] Hecho `test_configurar_logging_aplica_filtro_a_handlers()` — Cubre configurar logging aplica filtro a handlers.
- [x] Hecho `test_formatter_oculta_token_en_traceback()` — Cubre formatter oculta token en traceback.
- [x] Hecho `test_formatter_no_altera_sin_token_o_con_placeholder()` — Cubre formatter no altera sin token o con placeholder.

#### `tests/test_handlers/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_handlers/test_admin.py`

Rol: Tests del panel de administración

Estado: [x] Hecho

- [x] Hecho `temp_assets()` — Cubre temp assets.
- [x] Hecho `test_cmd_admin_muestra_menu_para_admin()` — Cubre cmd admin muestra menu para admin.
- [x] Hecho `test_cmd_admin_rechaza_no_admin()` — Cubre cmd admin rechaza no admin.
- [x] Hecho `test_admin_estado_muestra_modo_sin_secretos()` — Cubre admin estado muestra modo sin secretos.
- [x] Hecho `test_admin_estado_marca_modo_ai_integrado()` — Cubre admin estado marca modo ai integrado.
- [x] Hecho `test_admin_estado_rechaza_callback_no_admin()` — Cubre admin estado rechaza callback no admin.
- [x] Hecho `test_admin_listar_muestra_imagenes()` — Cubre admin listar muestra imagenes.
- [x] Hecho `test_admin_regenera_placeholder_existente_en_modo_mock()` — Cubre admin regenera placeholder existente en modo mock.
- [x] Hecho `test_admin_no_regenera_en_cache_only()` — Cubre admin no regenera en cache only.
- [x] Hecho `test_admin_listar_muestra_nombres_planos()` — Cubre admin listar muestra nombres planos.
- [x] Hecho `test_admin_listar_pagina_resultados()` — Cubre admin listar pagina resultados.
- [x] Hecho `test_admin_estado_muestra_tamano_en_kb()` — Cubre admin estado muestra tamano en kb.
- [x] Hecho `test_timeout_admin_avisa_y_cierra()` — Cubre timeout admin avisa y cierra.
- [x] Hecho `test_timeout_admin_sin_callback_avisa()` — Cubre timeout admin sin callback avisa.
- [x] Hecho `test_conversacion_admin_incluye_timeout_y_reentrada()` — Cubre conversacion admin incluye timeout y reentrada.
- [x] Hecho `test_admin_pide_confirmacion_para_reemplazar_imagen_real()` — Cubre admin pide confirmacion para reemplazar imagen real.
- [x] Hecho `test_admin_cancela_reemplazo_de_imagen_real()` — Cubre admin cancela reemplazo de imagen real.
- [x] Hecho `test_admin_pendientes_muestra_ausencias()` — Cubre admin pendientes muestra ausencias.
- [x] Hecho `test_admin_listar_recorta_nombres_largos()` — Cubre admin listar recorta nombres largos.
- [x] Hecho `test_admin_rechaza_nombre_de_ejercicio_demasiado_largo()` — Cubre admin rechaza nombre de ejercicio demasiado largo.
- [x] Hecho `test_admin_sube_imagen_real_desde_foto()` — Cubre admin sube imagen real desde foto.
- [x] Hecho `test_admin_rechaza_documento_no_imagen()` — Cubre admin rechaza documento no imagen.
- [x] Hecho `test_volver_menu_admin_restaura_el_menu()` — Cubre volver menu admin restaura el menu.
- [x] Hecho `test_cerrar_admin_cierra_la_conversacion()` — Cubre cerrar admin cierra la conversacion.
- [x] Hecho `test_cancelar_admin_cierra_desde_texto()` — Cubre cancelar admin cierra desde texto.
- [x] Hecho `test_flujos_admin_no_incluyen_backticks()` — Cubre flujos admin no incluyen backticks.

#### `tests/test_handlers/test_entreno.py`

Rol: Tests del flujo de entrenamientos

Estado: [x] Hecho

- [x] Hecho `test_extraer_prompt_usa_el_texto_del_mensaje()` — Cubre extraer prompt usa el texto del mensaje.
- [x] Hecho `test_extraer_prompt_cae_a_args_si_no_es_el_comando()` — Cubre extraer prompt cae a args si no es el comando.
- [x] Hecho `test_texto_opciones_no_duplica_grupo_del_nombre_de_asset()` — Cubre texto opciones no duplica grupo del nombre de asset.
- [x] Hecho `test_callback_entreno_caducado_avisa_al_usuario()` — Cubre callback entreno caducado avisa al usuario.
- [x] Hecho `test_cmd_entreno_sin_prompt_muestra_uso()` — Cubre cmd entreno sin prompt muestra uso.
- [x] Hecho `test_cmd_entreno_conserva_bloques_en_prompt_multilinea()` — Cubre cmd entreno conserva bloques en prompt multilinea.
- [x] Hecho `test_cmd_entreno_previsualiza_y_pide_confirmacion_sin_render_final()` — Cubre cmd entreno previsualiza y pide confirmacion sin render final.
- [x] Hecho `test_flujo_corregir_sustituye_y_confirma_con_rutas_finales()` — Cubre flujo corregir sustituye y confirma con rutas finales.
- [x] Hecho `test_confirmar_fallo_mantiene_sesion_y_reintento_usa_buffer_nuevo()` — Cubre confirmar fallo mantiene sesion y reintento usa buffer nuevo.
- [x] Hecho `test_doble_confirmacion_envia_una_sola_ficha()` — Cubre doble confirmacion envia una sola ficha.
- [x] Hecho `test_envio_final_reintenta_foto_y_documento_con_buffers_nuevos()` — Cubre envio final reintenta foto y documento con buffers nuevos.
- [x] Hecho `test_indice_obsoleto_no_descarta_la_sesion()` — Cubre indice obsoleto no descarta la sesion.
- [x] Hecho `test_cancelarytimeout_limpian_el_estado()` — Cubre cancelarytimeout limpian el estado.
- [x] Hecho `test_timeout_entreno_sin_callback_avisa()` — Cubre timeout entreno sin callback avisa.
- [x] Hecho `test_paginacion_de_ejercicios_en_correccion()` — Cubre paginacion de ejercicios en correccion.
- [x] Hecho `test_teclado_confirmacion_resalta_coincidencias_aproximadas()` — Cubre teclado confirmacion resalta coincidencias aproximadas.
- [x] Hecho `test_teclado_confirmacion_distingue_marcadores_y_aproximadas()` — Cubre teclado confirmacion distingue marcadores y aproximadas.
- [x] Hecho `test_teclado_confirmacion_combina_aproximadas_y_marcadores()` — Cubre teclado confirmacion combina aproximadas y marcadores.
- [x] Hecho `test_cmd_entreno_avisa_de_marcadores_antes_de_confirmar()` — Cubre cmd entreno avisa de marcadores antes de confirmar.
- [x] Hecho `test_reentrada_reemplaza_la_sesion_anterior()` — Cubre reentrada reemplaza la sesion anterior.
- [x] Hecho `test_teclado_ejercicios_recorta_etiquetas_largas()` — Cubre teclado ejercicios recorta etiquetas largas.
- [x] Hecho `test_cmd_entreno_rechaza_prompt_demasiado_largo()` — Cubre cmd entreno rechaza prompt demasiado largo.
- [x] Hecho `test_cmd_entreno_rechaza_demasiados_bloques()` — Cubre cmd entreno rechaza demasiados bloques.
- [x] Hecho `test_cmd_entreno_rechaza_demasiados_ejercicios()` — Cubre cmd entreno rechaza demasiados ejercicios.
- [x] Hecho `test_recibir_busqueda_rechaza_texto_demasiado_largo()` — Cubre recibir busqueda rechaza texto demasiado largo.
- [x] Hecho `test_botones_teclado_no_disparan_busqueda_y_conservan_sesion()` — Cubre botones teclado no disparan busqueda y conservan sesion.
- [x] Hecho `test_solicitar_busqueda_pide_texto_libre()` — Cubre solicitar busqueda pide texto libre.
- [x] Hecho `test_volver_desde_alternativas_retorna_al_listado()` — Cubre volver desde alternativas retorna al listado.
- [x] Hecho `test_editar_o_responder_fragmenta_texto_largo()` — Cubre editar o responder fragmenta texto largo.
- [x] Hecho `test_cmd_entreno_aplica_plantilla_por_alias_y_extrae_titulo()` — Cubre cmd entreno aplica plantilla por alias y extrae titulo.
- [x] Hecho `test_cmd_entreno_plantilla_inexistente_no_genera_ficha()` — Cubre cmd entreno plantilla inexistente no genera ficha.
- [x] Hecho `test_cmd_entreno_sin_prefijo_conserva_parseo_actual()` — Cubre cmd entreno sin prefijo conserva parseo actual.
- [x] Hecho `test_limite_de_ejercicios_se_aplica_despues_de_la_plantilla()` — Cubre limite de ejercicios se aplica despues de la plantilla.
- [x] Hecho `test_reintento_omite_paginas_ya_enviadas()` — Cubre reintento omite paginas ya enviadas.
- [x] Hecho `test_reintento_tras_fallo_en_documento_envia_solo_lo_pendiente()` — Cubre reintento tras fallo en documento envia solo lo pendiente.
- [x] Hecho `test_envio_completo_limpia_la_sesion()` — Cubre envio completo limpia la sesion.
- [x] Hecho `test_corregir_imagen_tras_fallo_reinicia_el_progreso()` — Cubre corregir imagen tras fallo reinicia el progreso.
- [x] Hecho `test_fallo_de_envio_indica_paginas_completadas()` — Cubre fallo de envio indica paginas completadas.

#### `tests/test_handlers/test_start_help.py`

Rol: Tests de start, help y teclado principal

Estado: [x] Hecho

- [x] Hecho `test_start_muestra_solo_generacion_y_admin()` — Cubre start muestra solo generacion y admin.
- [x] Hecho `test_help_oculta_admin_a_usuario_no_admin()` — Cubre help oculta admin a usuario no admin.
- [x] Hecho `test_help_muestra_uso_y_plantillas_disponibles()` — Cubre help muestra uso y plantillas disponibles.
- [x] Hecho `test_boton_generar_entrenamiento_muestra_uso()` — Cubre boton generar entrenamiento muestra uso.
- [x] Hecho `test_texto_no_reconocido_muestra_ayuda()` — Cubre texto no reconocido muestra ayuda.

#### `tests/test_health.py`

Rol: Tests del healthcheck

Estado: [x] Hecho

- [x] Hecho `test_latido_reciente_es_vigente()` — Cubre latido reciente es vigente.
- [x] Hecho `test_latido_antiguo_no_es_vigente()` — Cubre latido antiguo no es vigente.
- [x] Hecho `test_latido_inexistente_no_es_vigente()` — Cubre latido inexistente no es vigente.
- [x] Hecho `test_main_usa_ruta_configurada()` — Cubre main usa ruta configurada.
- [x] Hecho `test_main_devuelve_error_si_latido_es_antiguo()` — Cubre main devuelve error si latido es antiguo.

#### `tests/test_readme_status.py`

Rol: Tests de coherencia del bloque de estado del README

Estado: [x] Hecho

- [x] Hecho `test_readme_status_markers()` — Cubre readme status markers.
- [x] Hecho `test_manifest_covers_all_files_and_symbols()` — Cubre manifest covers all files and symbols.
- [x] Hecho `test_readme_status_block_is_current()` — Cubre readme status block is current.

#### `tests/test_services/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_services/test_image_provider.py`

Rol: Tests de caché, fuzzy, locks y regeneración de imágenes

Estado: [x] Hecho

- [x] Hecho `test_normaliza_nombres_y_archivos()` — Cubre normaliza nombres y archivos.
- [x] Hecho `test_resolve_uses_local_cache_before_provider()` — Cubre resolve uses local cache before provider.
- [x] Hecho `test_mock_provider_aisla_placeholders_y_no_los_reporta_como_cache()` — Cubre mock provider aisla placeholders y no los reporta como cache.
- [x] Hecho `test_cache_only_missing_raises()` — Cubre cache only missing raises.
- [x] Hecho `test_ai_provider_sirve_cache_y_genera_imagen()` — Cubre ai provider sirve cache y genera imagen.
- [x] Hecho `test_ai_provider_rechaza_respuesta_sin_imagen()` — Cubre ai provider rechaza respuesta sin imagen.
- [x] Hecho `test_concurrent_mock_generation_creates_single_file()` — Cubre concurrent mock generation creates single file.
- [x] Hecho `test_invalidar_cache_imagen_archiva_en_vez_de_borrar()` — Cubre invalidar cache imagen archiva en vez de borrar.
- [x] Hecho `test_resuelve_grupo_en_carpeta_plana()` — Cubre resuelve grupo en carpeta plana.
- [x] Hecho `test_listar_imagenes_filtra_por_grupo_y_ignora_webp()` — Cubre listar imagenes filtra por grupo y ignora webp.
- [x] Hecho `test_busca_por_palabras_clave_y_fuzzy()` — Cubre busca por palabras clave y fuzzy.
- [x] Hecho `test_resolucion_aproximada_registra_consulta_y_candidato()` — Cubre resolucion aproximada registra consulta y candidato.
- [x] Hecho `test_coincidencia_parcial_reduce_confianza_segun_partes_resueltas()` — Cubre coincidencia parcial reduce confianza segun partes resueltas.
- [x] Hecho `test_consultas_biceps_resuelven_con_cobertura_completa()` — Cubre consultas biceps resuelven con cobertura completa.
- [x] Hecho `test_alias_se_comprueba_una_sola_vez_dentro_del_ttl()` — Cubre alias se comprueba una sola vez dentro del ttl.
- [x] Hecho `test_tokens_con_alias_se_cachean_y_siguen_a_los_alias()` — Cubre tokens con alias se cachean y siguen a los alias.
- [x] Hecho `test_invalidar_cache_imagen_solo_exacto()` — Cubre invalidar cache imagen solo exacto.
- [x] Hecho `test_regenerar_imagen_no_sobrescribe_una_imagen_real()` — Cubre regenerar imagen no sobrescribe una imagen real.
- [x] Hecho `test_regenerar_imagen_actualiza_placeholder_aislado()` — Cubre regenerar imagen actualiza placeholder aislado.
- [x] Hecho `test_regenerar_imagen_retira_placeholder_antiguo_de_la_raiz()` — Cubre regenerar imagen retira placeholder antiguo de la raiz.
- [x] Hecho `test_archivar_imagen_mueve_a_carpeta_oculta()` — Cubre archivar imagen mueve a carpeta oculta.
- [x] Hecho `test_es_placeholder_distingue_png_real_y_archivo_invalido()` — Cubre es placeholder distingue png real y archivo invalido.
- [x] Hecho `test_registra_y_resume_ejercicios_sin_imagen()` — Cubre registra y resume ejercicios sin imagen.
- [x] Hecho `test_resumen_descarta_ejercicios_que_ya_tienen_imagen()` — Cubre resumen descarta ejercicios que ya tienen imagen.
- [x] Hecho `test_registro_sin_imagen_se_compacta_al_superar_el_limite()` — Cubre registro sin imagen se compacta al superar el limite.
- [x] Hecho `test_resolve_exercise_image_registra_ausencia_real()` — Cubre resolve exercise image registra ausencia real.
- [x] Hecho `test_regenerar_imagen_fallida_conserva_el_placeholder()` — Cubre regenerar imagen fallida conserva el placeholder.
- [x] Hecho `test_atomic_save_limpia_temporal_si_falla()` — Cubre atomic save limpia temporal si falla.
- [x] Hecho `test_listar_imagenes_ignora_entradas_inaccesibles()` — Cubre listar imagenes ignora entradas inaccesibles.

#### `tests/test_services/test_workout_images.py`

Rol: Tests de asignación y alternativas de imágenes

Estado: [x] Hecho

- [x] Hecho `_crear_assets()` — Cubre  crear assets.
- [x] Hecho `test_etiqueta_asignacion_no_repite_grupo()` — Cubre etiqueta asignacion no repite grupo.
- [x] Hecho `test_resolve_workout_images_mantiene_orden_y_origen()` — Cubre resolve workout images mantiene orden y origen.
- [x] Hecho `test_resolve_workout_images_marca_sin_imagen_en_cache_only()` — Cubre resolve workout images marca sin imagen en cache only.
- [x] Hecho `test_buscar_alternativas_usa_grupo_y_excluye_actual()` — Cubre buscar alternativas usa grupo y excluye actual.
- [x] Hecho `test_nombre_compuesto_resuelve_una_parte_y_ofrece_la_otra()` — Cubre nombre compuesto resuelve una parte y ofrece la otra.
- [x] Hecho `test_nombre_compuesto_sin_imagenes_usa_placeholder()` — Cubre nombre compuesto sin imagenes usa placeholder.
- [x] Hecho `test_prompt_biceps_con_polea_y_concentrado_resuelve_cache_y_alternativas()` — Cubre prompt biceps con polea y concentrado resuelve cache y alternativas.
- [x] Hecho `test_buscar_alternativas_con_texto_libre()` — Cubre buscar alternativas con texto libre.
- [x] Hecho `test_aplicar_reemplazo_solo_cambia_la_asignacion_elegida()` — Cubre aplicar reemplazo solo cambia la asignacion elegida.
- [x] Hecho `test_aviso_sin_imagen_real_lista_solo_los_marcadores()` — Cubre aviso sin imagen real lista solo los marcadores.
- [x] Hecho `test_descripcion_de_imagen_ai_no_se_confunde_con_sin_imagen()` — Cubre descripcion de imagen ai no se confunde con sin imagen.

#### `tests/test_services/test_workout_parser.py`

Rol: Tests del parseo de prompts

Estado: [x] Hecho

- [x] Hecho `test_parse_workout_prompt_extracts_sets_reps_distance_rest()` — Cubre parse workout prompt extracts sets reps distance rest.
- [x] Hecho `test_parse_workout_prompt_extrae_titulo_al_inicio()` — Cubre parse workout prompt extrae titulo al inicio.
- [x] Hecho `test_parse_workout_prompt_extrae_titulo_con_punto_y_coma()` — Cubre parse workout prompt extrae titulo con punto y coma.
- [x] Hecho `test_titulo_puede_terminar_en_salto_de_linea()` — Cubre titulo puede terminar en salto de linea.
- [x] Hecho `test_parse_workout_prompt_titulo_solo_se_extrae_al_inicio()` — Cubre parse workout prompt titulo solo se extrae al inicio.
- [x] Hecho `test_parse_workout_prompt_fallback_single_exercise()` — Cubre parse workout prompt fallback single exercise.
- [x] Hecho `test_workout_to_telegram_text_contains_structure()` — Cubre workout to telegram text contains structure.
- [x] Hecho `test_series_por_segundos_pegado()` — Cubre series por segundos pegado.
- [x] Hecho `test_series_por_metros_pegado()` — Cubre series por metros pegado.
- [x] Hecho `test_series_por_minutos_pegado()` — Cubre series por minutos pegado.
- [x] Hecho `test_series_por_kilometros_pegado()` — Cubre series por kilometros pegado.
- [x] Hecho `test_varios_ejercicios_separados_por_coma_sin_cabecera()` — Cubre varios ejercicios separados por coma sin cabecera.
- [x] Hecho `test_series_con_espacio_entre_numero_y_unidad()` — Cubre series con espacio entre numero y unidad.
- [x] Hecho `test_series_por_metros_con_palabra_completa()` — Cubre series por metros con palabra completa.
- [x] Hecho `test_coma_decimal_no_separa_ejercicios()` — Cubre coma decimal no separa ejercicios.
- [x] Hecho `test_conjuncion_y_separa_solo_antes_de_un_patron_de_carga()` — Cubre conjuncion y separa solo antes de un patron de carga.
- [x] Hecho `test_y_separa_cuando_la_carga_va_detras_del_nombre()` — Cubre y separa cuando la carga va detras del nombre.
- [x] Hecho `test_descanso_no_cuenta_como_carga_para_separar_por_y()` — Cubre descanso no cuenta como carga para separar por y.
- [x] Hecho `test_no_se_pierde_conector_intermedio()` — Cubre no se pierde conector intermedio.
- [x] Hecho `test_peso_se_guarda_en_load_sin_contaminar_nombre()` — Cubre peso se guarda en load sin contaminar nombre.
- [x] Hecho `test_porcentaje_queda_como_intensidad()` — Cubre porcentaje queda como intensidad.
- [x] Hecho `test_load_aparece_en_resumen_y_linea_telegram()` — Cubre load aparece en resumen y linea telegram.
- [x] Hecho `test_prefijos_superserie_se_separan_del_nombre()` — Cubre prefijos superserie se separan del nombre.
- [x] Hecho `test_linea_telegram_sin_superserie_no_cambia()` — Cubre linea telegram sin superserie no cambia.
- [x] Hecho `test_conectores_al_inicio_o_final_se_limpian()` — Cubre conectores al inicio o final se limpian.
- [x] Hecho `test_rondas_con_varios_ejercicios_se_dividen()` — Cubre rondas con varios ejercicios se dividen.
- [x] Hecho `test_ejemplo_de_la_ayuda_del_bot()` — Cubre ejemplo de la ayuda del bot.
- [x] Hecho `test_nombres_de_bloque_conservan_siglas()` — Cubre nombres de bloque conservan siglas.
- [x] Hecho `test_prompt_vacio_lanza_value_error()` — Cubre prompt vacio lanza value error.
- [x] Hecho `test_entrada_larga_y_hostil_no_crashea()` — Cubre entrada larga y hostil no crashea.
- [x] Hecho `test_amrap_con_limite_y_lista_de_ejercicios()` — Cubre amrap con limite y lista de ejercicios.
- [x] Hecho `test_rondas_se_asignan_al_bloque_y_las_reps_se_limpian()` — Cubre rondas se asignan al bloque y las reps se limpian.
- [x] Hecho `test_reps_promovidas_no_alteran_nombres_que_empiezan_por_numeros()` — Cubre reps promovidas no alteran nombres que empiezan por numeros.
- [x] Hecho `test_emom_con_limite()` — Cubre emom con limite.
- [x] Hecho `test_rpe_y_rir_se_guardan_como_intensidad()` — Cubre rpe y rir se guardan como intensidad.
- [x] Hecho `test_cabecera_de_bloque_incluye_formato_limite_y_rondas()` — Cubre cabecera de bloque incluye formato limite y rondas.

#### `tests/test_services/test_workout_parser_anexo_b.py`

Rol: Batería completa de casos del Anexo B para el parser

Estado: [x] Hecho

- [x] Hecho `ejercicios()` — Cubre ejercicios.
- [x] Hecho `uno()` — Cubre uno.
- [x] Hecho `test_prompt_vacio_lanza_valueerror()` — Cubre prompt vacio lanza valueerror.
- [x] Hecho `test_texto_sin_estructura_se_trata_como_un_ejercicio()` — Cubre texto sin estructura se trata como un ejercicio.
- [x] Hecho `test_series_por_repeticiones()` — Cubre series por repeticiones.
- [x] Hecho `test_series_por_segundos_pegado()` — Cubre series por segundos pegado.
- [x] Hecho `test_series_por_metros_pegado()` — Cubre series por metros pegado.
- [x] Hecho `test_series_por_minutos_pegado()` — Cubre series por minutos pegado.
- [x] Hecho `test_series_por_kilometros()` — Cubre series por kilometros.
- [x] Hecho `test_series_solo()` — Cubre series solo.
- [x] Hecho `test_rondas()` — Cubre rondas.
- [x] Hecho `test_reps_solo()` — Cubre reps solo.
- [x] Hecho `test_descansos()` — Cubre descansos.
- [x] Hecho `test_el_descanso_no_se_confunde_con_duracion()` — Cubre el descanso no se confunde con duracion.
- [x] Hecho `test_duracion_suelta()` — Cubre duracion suelta.
- [x] Hecho `test_duracion_con_decimal_y_coma()` — Cubre duracion con decimal y coma.
- [x] Hecho `test_distancia_suelta()` — Cubre distancia suelta.
- [x] Hecho `test_distancia_en_metros()` — Cubre distancia en metros.
- [x] Hecho `test_bloques_con_cabecera()` — Cubre bloques con cabecera.
- [x] Hecho `test_bloques_en_lineas_separadas()` — Cubre bloques en lineas separadas.
- [x] Hecho `test_cabecera_en_ingles()` — Cubre cabecera en ingles.
- [x] Hecho `test_sin_cabecera_un_solo_bloque_por_defecto()` — Cubre sin cabecera un solo bloque por defecto.
- [x] Hecho `test_bloque_vacio_no_se_genera()` — Cubre bloque vacio no se genera.
- [x] Hecho `test_varios_ejercicios_separados_por_coma_sin_cabecera()` — Cubre varios ejercicios separados por coma sin cabecera.
- [x] Hecho `test_varios_ejercicios_separados_por_coma_con_cabecera()` — Cubre varios ejercicios separados por coma con cabecera.
- [x] Hecho `test_varios_ejercicios_con_punto_y_coma_y_saltos_de_linea()` — Cubre varios ejercicios con punto y coma y saltos de linea.
- [x] Hecho `test_comas_dentro_del_nombre_no_parten_el_ejercicio()` — Cubre comas dentro del nombre no parten el ejercicio.
- [x] Hecho `test_rondas_con_varios_ejercicios()` — Cubre rondas con varios ejercicios.
- [x] Hecho `test_no_se_pierden_preposiciones_significativas()` — Cubre no se pierden preposiciones significativas.
- [x] Hecho `test_peso_no_contamina_el_nombre()` — Cubre peso no contamina el nombre.
- [x] Hecho `test_numeracion_de_lista_se_elimina()` — Cubre numeracion de lista se elimina.
- [x] Hecho `test_el_numero_inicial_de_las_series_no_se_confunde_con_lista()` — Cubre el numero inicial de las series no se confunde con lista.
- [x] Hecho `test_acentos_y_mayusculas_se_conservan()` — Cubre acentos y mayusculas se conservan.
- [x] Hecho `test_espacios_y_tabuladores_extra()` — Cubre espacios y tabuladores extra.
- [x] Hecho `test_entradas_hostiles_no_rompen_ni_cuelgan()` — Cubre entradas hostiles no rompen ni cuelgan.
- [x] Hecho `test_prompt_largo_termina_en_tiempo_razonable()` — Cubre prompt largo termina en tiempo razonable.
- [x] Hecho `test_titulo_por_defecto_y_personalizado()` — Cubre titulo por defecto y personalizado.
- [x] Hecho `test_se_conserva_el_prompt_original()` — Cubre se conserva el prompt original.
- [x] Hecho `test_ejemplo_de_la_ayuda_del_bot()` — Cubre ejemplo de la ayuda del bot.
- [x] Hecho `test_to_telegram_text_incluye_todos_los_ejercicios()` — Cubre to telegram text incluye todos los ejercicios.

#### `tests/test_services/test_workout_renderer.py`

Rol: Tests del renderizado de imágenes

Estado: [x] Hecho

- [x] Hecho `test_render_workout_image_smoke()` — Cubre render workout image smoke.
- [x] Hecho `test_render_workout_image_includes_logo()` — Cubre render workout image includes logo.
- [x] Hecho `test_render_workout_image_no_muestra_prompt_por_defecto()` — Cubre render workout image no muestra prompt por defecto.
- [x] Hecho `test_render_muestra_etiquetas_de_superserie_y_omite_etiquetas_normales()` — Cubre render muestra etiquetas de superserie y omite etiquetas normales.
- [x] Hecho `test_render_workout_image_muestra_prompt_si_se_activa()` — Cubre render workout image muestra prompt si se activa.
- [x] Hecho `test_layout_cabecera_separa_titulo_y_primer_bloque()` — Cubre layout cabecera separa titulo y primer bloque.
- [x] Hecho `test_render_workout_image_without_logo()` — Cubre render workout image without logo.
- [x] Hecho `test_render_assignment_preview_genera_png()` — Cubre render assignment preview genera png.
- [x] Hecho `test_render_workout_image_usa_rutas_confirmadas()` — Cubre render workout image usa rutas confirmadas.
- [x] Hecho `test_render_workout_pages_divide_ficha_larga()` — Cubre render workout pages divide ficha larga.
- [x] Hecho `test_paginas_reparten_ejercicios_sin_perder_ni_duplicar()` — Cubre paginas reparten ejercicios sin perder ni duplicar.

#### `tests/test_services/test_workout_templates.py`

Rol: Tests de validación y caché de plantillas TOML

Estado: [x] Hecho

- [x] Hecho `_escribir()` — Cubre  escribir.
- [x] Hecho `test_cargar_plantillas_validas_crea_modelos_inmutables()` — Cubre cargar plantillas validas crea modelos inmutables.
- [x] Hecho `test_rechaza_ids_duplicados()` — Cubre rechaza ids duplicados.
- [x] Hecho `test_rechaza_alias_duplicados_entre_plantillas()` — Cubre rechaza alias duplicados entre plantillas.
- [x] Hecho `test_archivo_ausente_desactiva_plantillas_sin_lanzar_error()` — Cubre archivo ausente desactiva plantillas sin lanzar error.
- [x] Hecho `test_toml_corrupto_desactiva_plantillas_sin_lanzar_error()` — Cubre toml corrupto desactiva plantillas sin lanzar error.
- [x] Hecho `test_excede_limite_de_bloques_desactiva_plantilla()` — Cubre excede limite de bloques desactiva plantilla.
- [x] Hecho `test_archivo_inicial_contiene_siete_plantillas_y_alias_en_espanol()` — Cubre archivo inicial contiene siete plantillas y alias en espanol.
- [x] Hecho `test_prefijos_pueden_separarse_con_saltos_de_linea()` — Cubre prefijos pueden separarse con saltos de linea.
- [x] Hecho `test_cache_se_invalida_al_cambiar_mtime()` — Cubre cache se invalida al cambiar mtime.
- [x] Hecho `test_aplicar_plantilla_conserva_y_distribuye_en_orden_ejercicios_por_y()` — Cubre aplicar plantilla conserva y distribuye en orden ejercicios por y.
- [x] Hecho `test_aplicar_plantilla_respeta_cabecera_y_metadatos_existentes()` — Cubre aplicar plantilla respeta cabecera y metadatos existentes.
- [x] Hecho `test_aplicar_plantilla_elimina_bloques_vacios_y_recalcula_claves()` — Cubre aplicar plantilla elimina bloques vacios y recalcula claves.

#### `tests/test_sesiones.py`

Rol: Tests de validación y recuperación de sesiones de /entreno

Estado: [x] Hecho

- [x] Hecho `_workout()` — Cubre  workout.
- [x] Hecho `_sesion()` — Cubre  sesion.
- [x] Hecho `test_sesion_actual_es_valida()` — Cubre sesion actual es valida.
- [x] Hecho `test_sesion_sin_version_se_descarta_al_recuperarla()` — Cubre sesion sin version se descarta al recuperarla.
- [x] Hecho `test_mapa_de_sesiones_con_tipo_inesperado_se_reinicia()` — Cubre mapa de sesiones con tipo inesperado se reinicia.

#### `tests/test_utils/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_utils/test_auth.py`

Rol: Tests de autorización real

Estado: [x] Hecho

- [x] Hecho `test_chat_privado_solo_acepta_privados()` — Cubre chat privado solo acepta privados.
- [x] Hecho `test_usuario_autorizado_requiere_chat_privado()` — Cubre usuario autorizado requiere chat privado.
- [x] Hecho `test_desconocido_no_responde_por_defecto_pero_es_configurable()` — Cubre desconocido no responde por defecto pero es configurable.
- [x] Hecho `test_usuario_admin_requiere_privado_y_lista_admin()` — Cubre usuario admin requiere privado y lista admin.
- [x] Hecho `test_no_admin_solo_recibe_respuesta_si_esta_autorizado()` — Cubre no admin solo recibe respuesta si esta autorizado.
- [x] Hecho `test_admin_no_es_rechazado()` — Cubre admin no es rechazado.

#### `tests/test_utils/test_fonts.py`

Rol: Tests de carga cacheada y fuente empaquetada

Estado: [x] Hecho

- [x] Hecho `test_load_font_cachea_misma_instancia()` — Cubre load font cachea misma instancia.
- [x] Hecho `test_load_font_funciona_sin_fuentes_del_sistema()` — Cubre load font funciona sin fuentes del sistema.

#### `tests/test_utils/test_telegram_retry.py`

Rol: Tests de reintentos y helpers seguros de Telegram

Estado: [x] Hecho

- [x] Hecho `test_retry_after_espera_y_reintenta()` — Cubre retry after espera y reintenta.
- [x] Hecho `test_retry_after_timedelta_espera_y_reintenta()` — Cubre retry after timedelta espera y reintenta.
- [x] Hecho `test_network_error_retries_con_backoff()` — Cubre network error retries con backoff.
- [x] Hecho `test_agota_reintentos_y_relanza()` — Cubre agota reintentos y relanza.
- [x] Hecho `test_devuelve_primera_respuesta_exitosa()` — Cubre devuelve primera respuesta exitosa.
- [x] Hecho `test_bad_request_no_se_reintenta()` — Cubre bad request no se reintenta.
- [x] Hecho `test_forbidden_no_se_reintenta()` — Cubre forbidden no se reintenta.
- [x] Hecho `test_max_retries_invalido()` — Cubre max retries invalido.
- [x] Hecho `test_dividir_texto_corto_no_cambia()` — Cubre dividir texto corto no cambia.
- [x] Hecho `test_dividir_texto_largo_por_lineas()` — Cubre dividir texto largo por lineas.
- [x] Hecho `test_dividir_texto_linea_unica_gigante()` — Cubre dividir texto linea unica gigante.
- [x] Hecho `test_safe_answer_ignora_query_caducada()` — Cubre safe answer ignora query caducada.
- [x] Hecho `test_safe_edit_cae_a_mensaje_nuevo_si_no_puede_editar()` — Cubre safe edit cae a mensaje nuevo si no puede editar.
- [x] Hecho `test_safe_edit_no_envia_mensaje_si_no_hay_cambios()` — Cubre safe edit no envia mensaje si no hay cambios.
- [x] Hecho `test_menu_global_y_admin_solo_con_generacion_y_admin()` — Cubre menu global y admin solo con generacion y admin.

### Infraestructura

#### `.dockerignore`

Rol: Exclusiones del contexto Docker

Estado: [x] Hecho

- Sin símbolos Python.

#### `.env.example`

Rol: Plantilla de variables de entorno

Estado: [x] Hecho

- Sin símbolos Python.

#### `.gitattributes`

Rol: Normalización de finales de línea y reglas binarias

Estado: [x] Hecho

- Sin símbolos Python.

#### `.github/workflows/ci.yml`

Rol: Workflow unificado de calidad, tests y publicación de la imagen Docker

Estado: [x] Hecho

- Sin símbolos Python.

#### `.gitignore`

Rol: Exclusiones de Git

Estado: [x] Hecho

- Sin símbolos Python.

#### `Dockerfile`

Rol: Imagen Python 3.13-slim con usuario uid 1000 y healthcheck

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-compose.nas.yml`

Rol: Orquestación para NAS UGREEN con imagen GHCR

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-compose.yml`

Rol: Orquestación local con volumen de datos y healthcheck

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-entrypoint.sh`

Rol: Ajusta propietario de data y baja privilegios

Estado: [x] Hecho

- Sin símbolos Python.

#### `pyproject.toml`

Rol: Metadatos, dependencias y extras de desarrollo

Estado: [x] Hecho

- Sin símbolos Python.

#### `requirements.txt`

Rol: Dependencias de ejecución fijadas

Estado: [x] Hecho

- Sin símbolos Python.

#### `scripts/generate_readme_status.py`

Rol: Generador del bloque de estado del README

Estado: [x] Hecho

- [x] Hecho `read_manifest()` — Carga el manifiesto TOML de estado.
- [x] Hecho `discover_python_symbols()` — Inventa funciones y clases mediante AST.
- [x] Hecho `discover_files()` — Descubre los archivos Python y de infraestructura incluidos.
- [x] Hecho `validate_manifest()` — Detecta entradas faltantes, obsoletas o con estado inválido.
- [x] Hecho `build_report()` — Genera el bloque Markdown de estado.
- [x] Hecho `extract_block()` — Extrae el contenido actual entre marcadores.
- [x] Hecho `replace_block()` — Reemplaza solo el contenido entre marcadores.
- [x] Hecho `main()` — Implementa los modos write y check del generador.

#### `scripts/status_manifest.toml`

Rol: Fuente curada de estados, roles, hitos y pendientes

Estado: [x] Hecho

- Sin símbolos Python.

### Documentación

#### `README.md`

Rol: Documentación de uso, configuración, despliegue y estado generado

Estado: [x] Hecho

- Sin símbolos Python.


### Pendientes agregados

- Global — Renormalizar finales de línea existentes con git add --renormalize . si se autoriza.
- Global — Que ConfiguredAIImageProvider devuelva un match propio (p. ej. «generada») en lugar del «sin imagen» por defecto.
- `src/handlers/entreno.py::_editar_o_responder` — Fallback implementado; falta test de fragmentación de texto.
<!-- STATUS:END -->

> El bloque anterior describe el estado real del bot archivo a archivo y función a función. Se genera desde el código y `scripts/status_manifest.toml`; no se edita a mano.

## Comandos

| Comando | Acceso | Descripción |
|---|---|---|
| `/start` | Usuarios autorizados | Bienvenida y lista de acciones disponibles |
| `/help` | Usuarios autorizados | Muestra la ayuda con las acciones disponibles |
| `/entreno <prompt>` | Usuarios autorizados | Genera el entrenamiento y envía su ficha visual |
| `/admin` | Solo administradores | Estado del bot, listado de imágenes y regeneración de la caché de ejercicios |

> El menú de comandos global (`start`, `help`, `entreno`) se configura con `BotCommandScopeAllPrivateChats`. Los administradores ven además `/admin` mediante `BotCommandScopeChat`.
>
> **El bot solo opera en chats privados.** Los comandos, botones y callbacks se ignoran fuera de un chat privado, aunque el usuario esté autorizado. Esto evita que los entrenamientos y el panel de administración se usen en grupos o supergrupos.

## Uso

Ejemplo de prompt:

```
/entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, 3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s
```

Las siete plantillas iniciales están en `assets/templates.toml`. `/help` muestra el formato de uso y la lista disponible. La plantilla predeterminada de fuerza en circuito admite estaciones o tiempos organizados por rondas.

Para superseries, marca cada ejercicio con `A1)`, `A1.` o `A1:` y su pareja con `A2`; la ficha muestra las etiquetas junto a los nombres.

El bot responde con el entrenamiento estructurado y una imagen PNG con una tarjeta por bloque. Cada ejercicio usa su imagen de la librería local si existe, con normalización de mayúsculas/acentos y matching difuso; si no, se genera una imagen mock con la paleta del club (modo `mock`). Los botones persistentes son **🤖 Generar entrenamiento** y **❓ Ayuda**.

Las sesiones activas de `/entreno` viven solo en memoria y se descartan al reiniciar el bot.

### Panel de administración

`/admin` abre un menú inline con:

- **📊 Estado**: proveedor de imágenes configurado, número y tamaño de imágenes en caché, paleta, logo y número de usuarios. No muestra tokens ni claves de API.
- **🖼️ Listar imágenes**: nombres de archivo de la librería local, todos en una carpeta plana.
- **🔄 Regenerar imagen**: pide el nombre de un ejercicio, elimina su imagen exacta bajo `filelock` y genera un PNG con nombre normalizado. Acepta pistas de grupo, por ejemplo `pecho press banca`. Solo disponible con `IMAGE_PROVIDER_MODE=mock`; en `cache_only` se rechaza para no borrar imágenes aportadas manualmente.
- **Cerrar** o `/cancel`: termina el panel.

## Estructura del proyecto

```
NoLimitsBot/
├── main.py                     # Entry point (delega en src/bot.py)
├── pyproject.toml              # Dependencias y metadatos
├── Dockerfile                  # Imagen Docker
├── docker-compose.yml          # Orquestación local
├── docker-compose.nas.yml      # Orquestación para NAS UGREEN
├── .env.example                # Plantilla de variables de entorno
│
├── src/
│   ├── config.py               # Token, usuarios, rutas y variables de imágenes
│   ├── club_palette.py         # Paleta HEX y estilo de renderizado
│   ├── bot.py                  # Bootstrap, registro de handlers y polling
│   ├── health.py               # Healthcheck local basado en el heartbeat
│   ├── models/
│   │   └── workout.py          # Workout / WorkoutBlock / Exercise
│   ├── handlers/
│   │   ├── start.py            # /start, /help y botones del teclado
│   │   ├── entreno.py          # /entreno -> texto + imagen
│   │   └── admin.py            # /admin -> estado, imágenes y regeneración
│   ├── services/
│   │   ├── workout_parser.py   # Prompt -> modelo Workout
│   │   ├── workout_renderer.py # Workout -> PNG con Pillow
│   │   ├── workout_templates.py # Plantillas de sesión configurables
│   │   └── image_provider.py   # Búsqueda plana/fuzzy + filelock + mock/AI
│   └── utils/
│       ├── auth.py             # Autorización de usuarios y administradores
│       └── telegram.py         # Reintentos, menú de comandos y respuestas
│
├── tests/                      # Tests (pytest + pytest-asyncio)
├── assets/branding/            # Logo del club
├── assets/fonts/               # DejaVuSans.ttf libre, usada por Pillow
├── assets/templates.toml       # Plantillas de sesión editables
└── data/                       # Datos y assets locales (volumen en Docker/NAS)
    └── assets/exercises/       # Librería plana solo PNG: <grupo>__<ejercicio>.png | <ejercicio>.png
        └── webp/               # Archivo histórico de WebP (no se lee)
```

## Arquitectura por capas

```
[ Handlers ]  →  [ Services ]  →  [ Utils / Config ]
     │                 │
     │  mensajes       │  lógica sin telegram
     ▼                 ▼
 cmd_entreno()     workout_parser.parse_workout_prompt()
 cmd_admin()       workout_renderer.render_workout_image()
                   image_provider.resolve_exercise_image()
```

- **Handlers**: reciben y responden mensajes de Telegram; delegan la lógica a servicios.
- **Services**: lógica de negocio sin imports de `telegram`; se testean sin mocks de la biblioteca.
- **Utils/Config**: autorización, reintentos, construcción de teclados y configuración centralizada.

## Configuración

Copia `.env.example` a `.env` y completa:

```env
TELEGRAM_BOT_TOKEN=123456789:ABCDEF1234567890
USUARIOS_AUTORIZADOS=123456789,987654321
USUARIOS_ADMIN=987654321
REPLY_ON_UNAUTHORIZED=false  # true responde una vez a desconocidos

IMAGE_PROVIDER_MODE=mock        # mock | cache_only | ai (futuro)
IMAGE_FUZZY_MIN_SCORE=85        # Umbral 0-100 del matching difuso
IMAGE_API_URL=
IMAGE_API_KEY=
IMAGE_MODEL=
EXERCISE_ASSETS_DIR=data/assets/exercises
TEMPLATES_PATH=assets/templates.toml  # TOML editable; por defecto, incluido en la imagen
SHOW_PROMPT_ON_CARD=false  # true muestra el prompt original completo en la ficha

CLUB_PALETTE=yellow_accent      # yellow_accent | black_dominant | yellow_black_blocks
CLUB_LOGO_PATH=assets/branding/icono.png
```

`USUARIOS_ADMIN` controla quién puede usar `/admin`; esos IDs también están autorizados para `/entreno`. El bot valida la configuración al arrancar (listas no vacías, modo de imágenes, umbral y paleta), comprueba que `data/` sea escribible y que la carpeta de imágenes también lo sea cuando se usa `mock`; aborta con un error legible si algo falla.

`TEMPLATES_PATH` permite seleccionar el TOML de plantillas; por defecto es `assets/templates.toml`, incluido en la imagen Docker. Para editarlo en el NAS sin reconstruir la imagen, guarda el archivo en `data/plantillas.toml`, monta `./data:/app/data` y configura `TEMPLATES_PATH=/app/data/plantillas.toml`. El archivo se vuelve a cargar cuando cambia su fecha de modificación.

Para aplicar una plantilla, usa `/entreno Plantilla: <nombre o alias> | <entrenamiento>`. Puedes combinarla con `Título: <título>` antes o después del prefijo de plantilla. `/help` muestra las plantillas disponibles.

Los timeouts de las conversaciones requieren `python-telegram-bot[job-queue]`; la dependencia ya está fijada en `requirements.txt` y `pyproject.toml`.

### Paleta y logo del club

- Paletas en `src/club_palette.py`: `yellow_accent`, `black_dominant`, `yellow_black_blocks`. Se seleccionan con `CLUB_PALETTE` al arrancar.
- El logo (`CLUB_LOGO_PATH`, por defecto `assets/branding/icono.png`) se inserta en cada ficha. Si no existe, se registra un warning y la ficha se genera igual.

### Imágenes de ejercicios (NAS-first)

- La librería es una **carpeta plana y solo PNG**: `EXERCISE_ASSETS_DIR` (por defecto `data/assets/exercises`). No hay subcarpetas por músculo y solo se lee el directorio raíz; `.locks/`, los archivos ocultos y la carpeta `webp/` se ignoran.
- Convención de nombres: `<grupo>__<ejercicio>.png` cuando aplica un grupo muscular (`pecho__press_banca.png`) o `<ejercicio>.png` para ejercicios genéricos/multi-grupo (`sled_push.png`). Se eliminan tildes, pasa a minúsculas y los separadores se unifican con `_`; `__` separa grupo y ejercicio.
- Los `.webp` se archivan en `exercises/webp/` como copia histórica: **no se leen** ni se usan para resolver ejercicios. Si se mueve esa carpeta, el bot sigue funcionando igual porque solo consume los PNG de la raíz.
- La caché plana se consulta **antes** de cualquier proveedor (`mock`, `ai` o `cache_only`) y las escrituras/regeneraciones siempre generan `.png` canónico.
- Resolución: coincidencia exacta por nombre completo o por ejercicio (ignorando el prefijo `<grupo>__`) → palabras clave → fuzzy con `rapidfuzz` y `IMAGE_FUZZY_MIN_SCORE` (por defecto `85`). Si el texto empieza por un grupo conocido, se prefiere ese prefijo.
- A igualdad de coincidencia se prefiere el archivo genérico sobre el prefijado por grupo. `/admin` y la invalidación solo borran coincidencias exactas.
- Con `mock`, si falta la imagen se genera una local con Pillow y la paleta del club; con `cache_only` solo se usan las ya presentes; con `ai` el punto de extensión está preparado pero sin API integrada.
- Escrituras, regeneraciones e invalidaciones usan `filelock` por ejercicio y escritura atómica (`.tmp` + `os.replace`) para evitar carreras en NAS.
- Para poblar la librería manualmente, copia el PNG directamente en la carpeta con el nombre normalizado. `/admin` permite regenerar una imagen concreta sin borrar el resto.

## Desarrollo

```bash
pip install -e ".[dev]"
python main.py
```

En Windows PowerShell, crea y usa el entorno virtual del proyecto para que la
instalación y el arranque utilicen el mismo intérprete:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m src.bot
```

### Tests

```bash
.venv\Scripts\python -m pytest tests/ -v
```

### Mantener el estado documentado

```bash
python scripts/generate_readme_status.py --write
python scripts/generate_readme_status.py --check
```

El generador descubre archivos, funciones, clases y métodos con `ast`; `scripts/status_manifest.toml` aporta el rol, el estado y las notas. Si se añade o elimina un símbolo de `src/` o `scripts/`, actualiza el manifest y vuelve a generar el bloque. El workflow `.github/workflows/ci.yml` verifica que el bloque esté alineado y ejecuta la suite de tests.

## Docker

```bash
docker compose up --build
```

> El entrypoint ajusta el propietario de `data/` al usuario del bot (uid 1000) y baja privilegios antes de ejecutar la aplicación. Si el NAS no permite `chown` (por ejemplo, un volumen SMB/CIFS), ejecuta una vez en el host `mkdir -p data && chown -R 1000:1000 data`.
>
> Para usar una librería externa de imágenes, monta el volumen sobre `/app/data/assets/exercises` (o configura `EXERCISE_ASSETS_DIR`).
>
> Para usar plantillas editables, guarda el TOML en `data/plantillas.toml` y añade `TEMPLATES_PATH=/app/data/plantillas.toml` al `.env`.

### Despliegue en NAS UGREEN (UGOS Pro)

El flujo recomendado es usar la imagen precompilada que publica `.github/workflows/ci.yml` en `ghcr.io/antoniio018/nolimits-bot:latest` en cada `git push` a `main`.

1. En la app **Docker** del NAS: **Proyecto → Crear** → nombre `nolimits-bot`.
2. Pega el contenido de `docker-compose.nas.yml` y pulsa **Implementar**.
3. En esa carpeta añade `.env` con token e IDs, y crea `data/` (puede estar vacía; el bot crea lo necesario).
4. Si no arranca, vuelve a pulsar **Implementar**.

Para actualizar: haz `git push` y después **Docker → Proyecto → `nolimits-bot` → ··· → Actualizar**. El estado en `data/` se conserva porque es un volumen.

> El bot solo hace llamadas salientes a Telegram (no abre puertos), por lo que no hace falta exponer red ni mapear puertos en el NAS.
>
> El healthcheck de Docker usa un **heartbeat local** (`data/heartbeat`, actualizado cada 60 s por el bot): `python -m src.health` devuelve error si el archivo no existe o tiene más de 120 s. Así se detecta un polling colgado, no solo que la API de Telegram responda.
