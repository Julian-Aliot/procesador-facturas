# Procesador de facturas · 1.0

Cada petición procesa exclusivamente sus documentos y genera un Excel de 20 columnas y copias ordenadas. Los envíos del mismo cliente permanecen separados. No se recupera historial ni se acumulan tandas. El usuario decide si combina los resultados después.

Repositorio: https://github.com/Julian-Aliot/procesador-facturas · rama main.

## Uso por chat

Abre el proyecto en Codex, adjunta un ZIP/PDF/imágenes y escribe:

> Procesa este ZIP para Empresa A.

El agente comprueba la última revisión de main, lee AGENTS.md y la Skill, pregunta el cliente sólo si falta, prepara una ejecución independiente e intenta entregar automáticamente el ZIP como adjunto descargable y en tu Drive conectado. No necesita registros ni Excels anteriores.

Si un PDF reúne varias facturas en páginas distintas y se pueden distinguir con seguridad, genera un PDF y una fila de Excel por factura. Las páginas de la misma factura permanecen juntas.

Para actualizar una copia antigua en otra cuenta:

> Descarga la última versión de main de https://github.com/Julian-Aliot/procesador-facturas en una carpeta nueva, lee AGENTS.md y sigue su Skill. Cada envío es independiente; no recuperes historial. Comprueba las dos capacidades de entrega según entrega.md y las dependencias antes de procesar.

Las instrucciones actualizadas exigen comprobar main antes de cada envío, sin sobrescribir cambios locales ni cambiar el código durante un procesamiento. Una copia antigua debe actualizarse una primera vez para incorporar esta regla.

## Preparación técnica

Python 3.10+, openpyxl, Node y @oai/artifact-tool. Para separar PDF por páginas se usa pypdf. Para leer PDF digital usa herramientas locales disponibles. Los escaneos requieren visión. El agente no llama a APIs externas de IA u OCR ni instala dependencias silenciosamente.

```bash
source 'NO TOCAR/herramientas/entorno-codex.sh'
python 'NO TOCAR/skills/procesador-facturas/scripts/envios.py' preparar --root . --cliente 'Empresa A' --archivos '/ruta/a/los/documentos-de-este-envio'
```

Si hay PDF que contienen varias facturas, Codex añade `--separaciones <plan.json>` según [envios.md](NO%20TOCAR/skills/procesador-facturas/references/envios.md). El comando devuelve envio y lote. Codex completa extraccion.json del lote tras leer los documentos. Después:

```bash
python 'NO TOCAR/skills/procesador-facturas/scripts/envios.py' completar --root . --envio '<envio devuelto>'
```

Sólo los documentos seleccionados se copian a una raíz aislada en NO TOCAR/trabajo/envios/<id>. Los resultados quedan en resultados/<cliente>/<id>. Los registros internos sirven para terminar/reintentar ese envío y nunca se cargan en uno nuevo.

## Excel y controles

20 columnas. UE por país UE-27; CONCEPTO TOTAL junto a CONCEPTO, con una viñeta y coste explícito por línea; Partida al final: COLABORADORAS u OTROS GASTOS según las reglas aprobadas. Ambigüedades y costes ausentes requieren revisión. No se inventan datos ni IVA cero.

Una fila y copia por documento compatible. Duplicados por número íntegro y total iguales únicamente dentro del envío. Todas las filas permanecen blancas y las duplicadas conservan un aviso en las notas. Se verifican originales, copias, filas, tipos de celda y enlaces relativos.

## Descarga directa, Drive y privacidad

Se intenta entregar el mismo ZIP por las dos vías, como adjunto descargable en la conversación y en una carpeta privada de Drive por cliente y ejecución. Se verifican ambas transferencias y se devuelven los enlaces reales disponibles. Si alguna vía falta o falla, se comunica como pendiente y se usa la otra. Los envíos anteriores se conservan sin sobrescribirlos. El ZIP incluye el Excel y facturas/ para mantener sus enlaces.

GitHub contiene sólo el programa. Documentos, resultados y controles están excluidos. No se suben allí facturas ni se hacen públicos los archivos de Drive. El complemento instalado no garantiza que sus herramientas estén disponibles en todos los chats.

## Pruebas

```bash
source 'NO TOCAR/herramientas/entorno-codex.sh'
python -m unittest discover -s 'NO TOCAR/tests' -v
```

Los módulos acumulativos antiguos se conservan por compatibilidad y no se usan sobre clientes principales en el flujo habitual. Ningún cambio de modo borra historiales anteriores.

Desde la versión 1.3, el ZIP incluye lineas-facturas.json para revisar bases, partidas y duraciones por línea en el gestor HTML. La hoja Facturas conserva sus 20 columnas.
