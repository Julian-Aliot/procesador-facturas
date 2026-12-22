"""Separa facturas por rangos de páginas identificados durante la lectura."""
from pathlib import Path

import facturas


def separar(source, work, plan):
    if not isinstance(plan, list):
        raise ValueError('El plan de separación debe ser una lista de PDF')
    if not plan:
        return []
    try:
        from pypdf import PdfReader, PdfWriter
        from pypdf.errors import PyPdfError
    except ImportError as ex:
        raise ValueError('Se necesita pypdf para separar PDF por páginas') from ex

    nombres = {p.name.casefold() for p in source.iterdir()}
    nombre = 'facturas-separadas'
    contador = 1
    while nombre.casefold() in nombres:
        nombre = f'facturas-separadas-{contador}'
        contador += 1

    stage = work / 'pdf-separados'
    stage.mkdir()
    cambios = []
    vistos = set()
    for entrada in plan:
        if not isinstance(entrada, dict) or not isinstance(entrada.get('archivo'), str):
            raise ValueError('Cada entrada del plan debe indicar el archivo PDF original')
        ruta = entrada['archivo']
        relative = Path(ruta)
        original = source / relative
        if (relative.is_absolute() or '..' in relative.parts or relative.as_posix() != ruta
                or original.suffix.lower() != '.pdf' or original.is_symlink() or not original.is_file()
                or not facturas.contenido_en(original.resolve(), source.resolve())):
            raise ValueError(f'El plan hace referencia a un PDF ajeno al envío: {ruta}')
        if ruta in vistos:
            raise ValueError(f'El PDF aparece dos veces en el plan: {ruta}')
        vistos.add(ruta)
        rangos = entrada.get('facturas')
        if not isinstance(rangos, list) or len(rangos) < 2:
            raise ValueError(f'Indica al menos dos facturas para separar {ruta}')

        partes = []
        try:
            with original.open('rb') as stream:
                reader = PdfReader(stream)
                paginas = len(reader.pages)
                siguiente = 1
                for rango in rangos:
                    if (not isinstance(rango, list) or len(rango) != 2
                            or any(type(n) is not int for n in rango)
                            or rango[0] != siguiente or not siguiente <= rango[1] <= paginas):
                        raise ValueError(f'Rangos fuera de orden, solapados o incompletos en {ruta}: {rango}')
                    siguiente = rango[1] + 1
                if siguiente != paginas + 1:
                    raise ValueError(f'El plan deja páginas sin asignar en {ruta}')

                grupo = Path(f'{len(cambios) + 1:04d}')
                (stage / grupo).mkdir()
                for indice, (desde, hasta) in enumerate(rangos, 1):
                    hoja = grupo / f'{facturas.seguro(original.stem)}_factura_{indice:02d}.pdf'
                    writer = PdfWriter()
                    writer.append(reader, pages=(desde - 1, hasta), import_outline=False)
                    writer.write(stage / hoja)
                    partes.append({'archivo': (Path(nombre) / hoja).as_posix(), 'paginas_originales': [desde, hasta]})
        except PyPdfError as ex:
            raise ValueError(f'No se puede separar el PDF {ruta}: {ex}') from ex

        cambios.append({'archivo_original': ruta, 'facturas': partes})

    # El inventario debe ver las partes, con el combinado conservado fuera de la entrada.
    for cambio in cambios:
        relative = Path(cambio['archivo_original'])
        respaldo = work / 'originales-pdf' / relative
        respaldo.parent.mkdir(parents=True, exist_ok=True)
        (source / relative).rename(respaldo)
    stage.rename(source / nombre)
    return cambios
