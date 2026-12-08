# Mejoras técnicas

Estado de los hallazgos pendientes de la evaluación técnica:

- [x] H-12: título personalizado y prompt opcional en la ficha.
- [x] H-16: botones persistentes gestionados sin perder la sesión de búsqueda.
- [x] H-13: campo `Exercise.load` y extracción de pesos `kg` en el parser.
- [x] H-10: DejaVuSans empaquetada y carga centralizada con caché.
- [x] H-17: funciones muertas eliminadas y parsing de stems unificado.
- [x] H-15: IDs de entorno factorizados y respuesta a desconocidos configurable.
- [x] H-08: locks por chat para confirmación y reintento de envío.
- [x] A: conjunción «y» como separador condicional de ejercicios en el parser.
- [x] B: plantillas de sesión.
  - [x] 1. Cargador TOML validado, inmutable y cacheado por mtime.
  - [x] 2. Aplicación de plantillas, distribución ordenada y bloques vacíos eliminados.
  - [x] 3. Activación por prefijo, título en cualquier orden y ayuda.
  - [x] 4. Siete plantillas iniciales incluidas en Docker y editables por ruta.
  - [x] 5. Superseries A1/A2 en parseo, texto, ficha y sesiones persistidas.
- [x] 0.1: `.vscode/settings.json` fuera del repositorio y `.vscode/` ignorado.
- [x] 0.2: backticks literales eliminados de los textos del panel admin.
- [x] 0.3: token oculto también en tracebacks mediante formatter de logging.
- [x] 1.1: progreso de envío por página guardado en la sesión y respetado al reintentar.
- [x] 1.2: el progreso de envío se reinicia al corregir una imagen.
- [x] 1.3: mensaje de fallo con el número de páginas completadas.

Validación actual: `323 passed`, con 7 advertencias informativas de PTB.
