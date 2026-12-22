"""Cada envío usa una raíz aislada: nunca recupera registros de otro envío."""
import argparse
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import clientes
import separar_pdf


def desglose_revision(item):
    datos = item['datos']
    moneda = datos.get('moneda')
    lineas = []
    bases = []
    registros = datos.get('lineas_concepto')
    for linea in registros if isinstance(registros, list) else []:
        if not isinstance(linea, dict) or not clientes.base.texto(linea.get('descripcion')):
            continue
        descripcion = linea['descripcion']
        duracion = linea.get('duracion_licencia')
        partida = linea.get('partida')
        evidencia = linea.get('evidencia')
        pagina = evidencia.get('pagina') if isinstance(evidencia, dict) else None
        trazable = (type(pagina) is int and pagina > 0
                    and clientes.base.texto(evidencia.get('texto')))
        base = linea.get('base_imponible')
        misma_moneda = (isinstance(moneda, str) and re.fullmatch(r'[A-Z]{3}', moneda)
                        and linea.get('moneda') in (None, moneda))
        try:
            valor = clientes.base.numero(base) if trazable and misma_moneda else None
        except ValueError:
            valor = None
        en_euros = clientes.base.importes_salida(
            {**datos, 'base_imponible': base}, None)[3] if valor is not None else None
        bases.append(valor)
        lineas.append({
            'descripcion': descripcion,
            'partida': partida if partida in ('COLABORADORAS', 'OTROS GASTOS') else None,
            'duracion_licencia': duracion if clientes.base.texto(duracion) and duracion in descripcion else None,
            'base_imponible': base if valor is not None else None,
            'base_eur': en_euros,
            'pagina': pagina if trazable else None,
        })
    try:
        reconciliada = (bool(bases) and len(lineas) == len(registros)
                        and all(base is not None for base in bases)
                        and sum(bases) == clientes.base.numero(datos.get('base_imponible')))
    except ValueError:
        reconciliada = False
    return {'archivo': 'facturas/' + item['archivo_final'],
            'moneda': moneda if isinstance(moneda, str) and re.fullmatch(r'[A-Z]{3}', moneda) else None,
            'marca': item.get('marca'), 'base_reconciliada': reconciliada, 'lineas': lineas}


def preparar(root, cliente, archivos, separaciones=None):
    root = Path(root).resolve()
    cfg = clientes.base.configuracion(root)
    # Valida el nombre antes de crear rutas.
    if not cliente or cliente.startswith('.') or clientes.re.search(r'[<>:"/\\|?*\x00-\x1f]',cliente) or cliente != cliente.rstrip(' .'):
        raise ValueError('Nombre de cliente no válido')
    selected = [Path(p).resolve() for p in archivos]
    if not selected or any(not p.exists() for p in selected):
        raise ValueError('Indica los archivos o carpetas de este envío')
    envio_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:12]
    area = root/'NO TOCAR/trabajo/envios'
    if not clientes.base.contenido_en(area.resolve(),root):
        raise ValueError('Área de envío fuera del proyecto')
    work = area/envio_id
    source = work/'entrada'/cliente
    source.mkdir(parents=True)
    for p in selected:
        destination = source/p.name
        if destination.exists():
            raise ValueError('Dos entradas tienen el mismo nombre; conserva carpetas distintas')
        if p.is_dir():
            if any(f.is_symlink() for f in p.rglob('*')):
                raise ValueError('El envío no admite enlaces simbólicos')
            if clientes.base.contenido_en(work,p):
                raise ValueError('La entrada no puede contener el área de ejecución')
            shutil.copytree(p,destination)
        else:
            shutil.copy2(p,destination)
    pdf_separados = separar_pdf.separar(source, work, separaciones) if separaciones is not None else []
    cfg.update(modo='clientes',entrada='entrada',resultados='resultados',control='NO TOCAR/control')
    config = work/'NO TOCAR/config/config.json';config.parent.mkdir(parents=True)
    config.write_text(json.dumps(cfg,ensure_ascii=False,indent=2))
    metadata = {'cliente':cliente,'envio_id':envio_id,'proyecto':str(root),'version':clientes.base.VERSION,
                'pdf_separados':pdf_separados}
    result = clientes.preparar(work,cfg,cliente)
    if not result.get('lote'):
        raise ValueError('El envío no contiene documentos compatibles')
    metadata['lote'] = result['lote']
    (work/'envio.json').write_text(json.dumps(metadata,indent=2))
    return dict(result,envio=str(work),envio_id=envio_id,alcance='solo este envío',pdf_separados=pdf_separados)


def completar(root, envio):
    root=Path(root).resolve();work=Path(envio).resolve()
    area=(root/'NO TOCAR/trabajo/envios').resolve()
    if work.parent != area or not clientes.base.contenido_en(area,root):
        raise ValueError('Envío fuera del proyecto')
    meta=json.loads((work/'envio.json').read_text())
    if meta['proyecto'] != str(root) or meta['envio_id'] != work.name:
        raise ValueError('Identidad de envío incorrecta')
    cfg=clientes.base.configuracion(work);cliente=meta['cliente']
    if meta.get('completado'):
        result=clientes.preparar(work,cfg,cliente)
    else:
        result=clientes.completar(work,cfg,cliente,meta['lote'])
        meta['completado']=True
        (work/'envio.json').write_text(json.dumps(meta,indent=2))
    source,destination,control=clientes.rutas(work,cfg,cliente)
    public=root/'resultados'/cliente/work.name
    if not clientes.base.contenido_en(public.resolve(),root/'resultados'):
        raise ValueError('Salida redirigida')
    if public.exists():
        # Una repetición sólo entrega la misma salida si todas sus copias coinciden.
        expected={str(p.relative_to(destination)):clientes.base.sha256(p) for p in destination.rglob('*') if p.is_file()}
        actual={str(p.relative_to(public)):clientes.base.sha256(p) for p in public.rglob('*') if p.is_file()}
        if actual != expected:raise ValueError('La entrega existente ha cambiado')
    else:
        shutil.copytree(destination,public)
    zip_path=work/('Resultados_'+cliente+'_'+work.name+'.zip')
    if not zip_path.exists():
        registro = clientes.registro(control,cliente,source)
        desglose = {'version': 1, 'cliente': cliente,
                    'facturas': [desglose_revision(item) for item in registro['archivos']]}
        temporal = work/('.empaquetado-'+uuid.uuid4().hex+'.zip')
        try:
            with ZipFile(temporal,'x',ZIP_DEFLATED) as z:
                for p in sorted(public.rglob('*')):
                    if p.is_file():
                        z.write(p,Path(cliente)/p.relative_to(public))
                z.writestr((Path(cliente)/'lineas-facturas.json').as_posix(),
                           json.dumps(desglose,ensure_ascii=False,allow_nan=False))
            temporal.replace(zip_path)
        finally:
            temporal.unlink(missing_ok=True)
    return dict(result,envio_id=work.name,excel=str(public/('Facturas_'+clientes.base.seguro(cliente,60)+'.xlsx')),carpeta_facturas=str(public/'facturas'),zip=str(zip_path),alcance='solo este envío',pdf_separados=meta.get('pdf_separados', []))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('accion',choices=['preparar','completar'])
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--cliente');parser.add_argument('--archivos',nargs='+');parser.add_argument('--envio')
    parser.add_argument('--separaciones', type=Path, help='Plan JSON de separación de PDF por páginas')
    args=parser.parse_args()
    try:
        if args.accion=='preparar':
            if not args.cliente or not args.archivos:parser.error('Faltan cliente o archivos')
            plan = clientes.base.leer(args.separaciones) if args.separaciones else []
            if not isinstance(plan, list):
                raise ValueError('El plan de separación debe ser una lista de PDF')
            result=preparar(args.root,args.cliente,args.archivos,plan)
        else:
            if not args.envio:parser.error('Falta --envio')
            if args.separaciones:parser.error('--separaciones se aplica al preparar el envío')
            result=completar(args.root,args.envio)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError) as ex:parser.exit(1,str(ex)+'\n')

if __name__=='__main__':main()
