# Vía de entrega privada en Google Drive

El usuario ha autorizado guardar el ZIP con el Excel de resultados dentro en su Google Drive conectado como parte de «procesa las facturas para <cliente>». No necesita repetir esta preferencia en cada tanda. Esta autorización no incluye hacer públicos los archivos ni compartirlos con terceros.

## Antes de procesar

Aplicar también la entrega directa de entrega.md. Comprobar que la sesión tiene una conexión de Drive con operaciones para subir archivos binarios existentes, no sólo buscar o leer. Que un complemento figure instalado no demuestra acceso de escritura. Si faltan herramientas, informar de que Drive está pendiente y continuar con el adjunto descargable de entrega.md. No cambies permisos ni conexiones silenciosamente. No uses la sesión web como sustituto automático de una conexión que no está disponible; sigue las reglas del entorno para cualquier alternativa.

## Destino y subida

Usa la cuenta de Drive conectada autorizada. Si hay varias cuentas y ninguna está seleccionada o identificada por el contexto, marcar Drive pendiente por cuenta ambigua y completar la entrega directa disponible. Reutiliza la carpeta de destino que el usuario haya indicado y cuyo identificador se haya verificado. Si no hay destino indicado, crea con las herramientas disponibles una carpeta privada «Procesador de facturas», y dentro una carpeta por cliente y otra por ejecución. Si aparecen varias carpetas homónimas sin un identificador previamente confirmado, marcar Drive pendiente por destino ambiguo y completar la entrega directa disponible. Conserva sus identificadores en configuración local excluida de Git para siguientes tandas.

Verifica el XLSX y el ZIP antes de subir según uso-sencillo.md. Subir únicamente el ZIP terminado con el Excel, facturas/ y lineas-facturas.json dentro. El Excel independiente se usa para comprobaciones locales. Conservar las salidas anteriores. Si la subida se interrumpe, comprobar metadatos del destino antes de repetir y reintentar la transferencia del mismo ZIP.

## Enlaces y respuesta

Verifica identificador, nombre, tipo y tamaño del ZIP y, cuando esté disponible, checksum o contenido. Devolver el enlace real etiquetado «ZIP en Drive» junto al adjunto descargable o su estado según entrega.md. Mantén los permisos privados. Informa de recuentos e incidencias junto al enlace.

Si no se puede subir, di «Procesamiento terminado; entrega por Drive pendiente: <causa concreta>». Conservar los archivos generados e intentar o completar el adjunto descargable según entrega.md. No sustituyas esta entrega por enlaces al visor de Codex presentados como descargas. Una carpeta local llamada downloads no garantiza descarga en el PC del usuario. No subas resultados a GitHub ni a servicios públicos.

Cada ejecución entrega sólo sus propios documentos. No busques ni recuperes historial en Drive y no combines entregas de un mismo cliente. La carpeta del cliente es organizativa, no una fuente de facturas previas. El usuario decide si combina archivos después.
