# NoLimitsBot

Bot de Telegram para distribuir planes de entrenamiento en PDF. Los PDFs se organizan por tipo/subtipo según su nombre de archivo y se indexan automáticamente.

## Comandos

| Comando | Acceso | Descripción |
|---|---|---|
| `/start` | Usuarios autorizados | Mensaje de bienvenida + teclado persistente |
| `/buscar [palabra]` | Usuarios autorizados | Navegar por tipo/subtipo, o buscar por texto con fuzzy matching |
| `/actualizar` | Solo admin | Reescaneo diferencial de la carpeta `Entrenamientos_PDF/` |
| `/etiquetas [palabra] [tags...]` | Usuarios autorizados | Añadir etiquetas a los entrenamientos, o gestionarlas interactivamente (añadir varias y borrar desde un menú). El nombre del archivo nunca cambia |
| `/descripcion` | Usuarios autorizados | Alias de `/etiquetas` |

> El menú de comandos (`/actualizar`) solo se muestra al admin (`USUARIOS_ADMIN`)
> mediante `BotCommandScopeChat`; el resto ve un menú global sin `/actualizar`.

## Estructura del proyecto

```
NoLimitsBot/
├── main.py                     # Entry point (delega en src/bot.py)
├── pyproject.toml              # Dependencias y metadatos
├── Dockerfile                  # Imagen Docker
├── docker-compose.yml          # Orquestación
├── .env.example                # Plantilla de variables de entorno
│
├── src/                        # Código fuente (paquete Python)
│   ├── config.py               # Configuración centralizada (token, rutas, logging)
│   ├── bot.py                  # Bootstrap de la aplicación + dispatch de callbacks
│   │
│   ├── handlers/               # Capa de presentación (Telegram)
│   │   ├── start.py            #   Comando /start
│   │   ├── buscar.py           #   Comando /buscar + callbacks de navegación
│   │   ├── actualizar.py       #   Comando /actualizar
│   │   └── etiquetas.py        #   Comando /etiquetas + callbacks + mensajes de texto
│   │
│   ├── services/               # Capa de negocio (sin dependencia directa de Telegram)
│   │   ├── indexer.py          #   Escaneo de PDFs, índice JSON, lock y caché
│   │   ├── searcher.py         #   Búsqueda difusa (rapidfuzz)
│   │   └── preview.py          #   Renderizado de PDF a PNG (pypdfium2 + Pillow)
│   │
│   └── utils/                  # Utilidades transversales
│       ├── auth.py             #   Autorización de usuarios y administradores
│       ├── telegram.py         #   Reintentos con backoff, teclados, envío de PDFs
│       └── file_helpers.py     #   Normalización de rutas, mtime, listado de PDFs
│
├── tests/                      # Tests (pytest + pytest-asyncio)
│   ├── conftest.py             #   Fixtures compartidas
│   ├── test_services/          #   Tests de servicios
│   │   ├── test_indexer.py     #     Indexación, parseo, migración, etiquetas
│   │   └── test_searcher.py    #     Búsqueda difusa con rapidfuzz
│   ├── test_handlers/          #   Tests de handlers
│   │   ├── test_handlers.py    #     Comandos y callbacks con mocks
│   │   ├── test_on_callback.py #     Dispatch global de callbacks
│   │   └── test_etiquetas_conversacion.py  # Flujo de edición con ConversationHandler
│   └── test_utils/             #   Tests de utilidades
│       └── test_telegram_retry.py  #     Reintentos y menús por scope
│
├── Entrenamientos_PDF/         # Carpeta con los PDFs (convenio: tipo_subtipo_descripcion.pdf)
└── data/                       # Estado persistente (índice, caché y estado de usuarios)
    ├── datos.json              # Índice generado automáticamente
    ├── bot_data.pickle         # Estado persistente de usuarios (PicklePersistence)
    └── cache/                  # Caché de previsualizaciones PNG
```

## Arquitectura por capas

El proyecto sigue una arquitectura en **3 capas**, separando responsabilidades de forma clara:

```
[ Handlers ]  →  [ Services ]  →  [ Utils / Config ]
     │                  │
     │    Reciben       │    Lógica de negocio pura
     │    mensajes      │    (sin imports de telegram)
     │    de Telegram   │
     ▼                  ▼
   cmd_buscar()      indexer.cargar_indice()
   cmd_etiquetas()   searcher.buscar_entrenamientos()
   on_callback()     preview.previsualizar_pdf()
```

- **Handlers**: solo reciben/responden mensajes de Telegram. Delegan toda la lógica a servicios.
- **Services**: lógica de negocio sin dependencia de `telegram`. Se testean sin mocking de la biblioteca.
- **Utils**: helpers reutilizables (auth, retry, construcción de teclados, I/O de archivos).
- **Config**: un módulo único con todas las rutas, token y listas de usuarios. Se puede parchear en tests.

## Convenio de nombres de PDF

Los archivos en `Entrenamientos_PDF/` deben seguir el formato:

```
{tipo}_{subtipo}_{descripción}.pdf
```

Ejemplos:
- `carrera_series_piramidal1000a200.pdf`
- `fuerza_core_abdominales.pdf`
- `hibrido_fuerza_pechotriceps.pdf`

El bot parsea automáticamente `tipo` y `subtipo` para la navegación por categorías.

## Configuración

Renombrar `.env.example` a `.env` y completar:

```
TELEGRAM_BOT_TOKEN=123456789:ABCDEF1234567890
USUARIOS_AUTORIZADOS=123456789,987654321
USUARIOS_ADMIN=987654321
```

## Desarrollo

```bash
pip install -e ".[dev]"
python main.py
```

### Tests

```bash
pip install pytest pytest-asyncio
python -m pytest tests/ -v
```

## Docker

```bash
docker compose up --build
```

> Al arrancar, el entrypoint del contenedor ajusta automáticamente el propietario
> de la carpeta `data/` (estado persistente: índice, caché y `bot_data.pickle`)
> al usuario del bot (uid 1000) y baja privilegios antes de ejecutar la aplicación.
>
> **Fallback** (solo si tu NAS no permite `chown` desde el contenedor, p. ej. un
> volumen SMB/CIFS): ejecuta en el host `mkdir -p data && chown -R 1000:1000 data`
> una vez. El bot avisa en los logs si `data/` no es escribible.

### Despliegue en NAS UGREEN (UGOS Pro)

El flujo recomendado para un NAS UGREEN es usar una **imagen precompilada**: un
workflow de GitHub Actions (`.github/workflows/docker.yml`) construye la imagen en
cada `git push` a `main` y la publica en `ghcr.io/antoniio018/nolimits-bot:latest`.
El NAS solo descarga la imagen, sin necesitar Git ni Docker para construir.

**Despliegue inicial:**

1. En la app **Docker** del NAS: **Proyecto → Crear** → nombre `nolimits-bot`.
   La GUI crea la carpeta `docker/nolimits-bot` en la carpeta compartida.
2. Pega el contenido de `docker-compose.nas.yml` y pulsa **Implementar**.
3. En esa carpeta (app **Archivos**) añade:
   - `.env` con el token y los IDs (`TELEGRAM_BOT_TOKEN`, `USUARIOS_AUTORIZADOS`, `USUARIOS_ADMIN`).
   - `Entrenamientos_PDF/` con tus PDFs.
   - `data/` (vacía; el bot crea el índice y el caché).
4. Si no arrancó, vuelve a pulsar **Implementar** en el proyecto.

**Actualizar a una nueva versión:**

1. Haz `git push` de los cambios: GitHub compila y publica la imagen nueva.
2. En el NAS: **Docker → Proyecto → `nolimits-bot` → ··· → Actualizar**.
   El estado (`data/`) y los PDFs se conservan porque son volúmenes.

**Añadir PDFs nuevos:** solo hay que copiarlos a `Entrenamientos_PDF/` y ejecutar
`/actualizar` en Telegram; no requiere reconstruir nada.

> El bot solo hace llamadas salientes a Telegram (no abre puertos), por lo que
> no hace falta exponer red ni mapear puertos en el NAS.
