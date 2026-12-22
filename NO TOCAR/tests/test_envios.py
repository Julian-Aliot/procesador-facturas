"""Envíos independientes: mismo cliente no implica acumulación."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
from openpyxl import load_workbook
from pypdf import PdfReader, PdfWriter

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'NO TOCAR/skills/procesador-facturas/scripts'))
import envios


def crear_pdf(path, anchos):
    writer = PdfWriter()
    for ancho in anchos:
        writer.add_blank_page(width=ancho, height=800)
    writer.write(path)


class SepararFacturasPDF(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'proyecto'
        self.source = Path(tmp.name) / 'seleccion'
        self.source.mkdir()
        self.combinado = self.source / 'Unificadas.pdf'
        crear_pdf(self.combinado, [401, 402, 403])
        config = self.root / 'NO TOCAR/config'
        config.mkdir(parents=True)
        (config / 'config.json').write_bytes((ROOT / 'NO TOCAR/config/config.json').read_bytes())

    def test_una_fila_y_un_pdf_por_factura(self):
        independiente = self.source / 'Independiente.pdf'
        crear_pdf(independiente, [501, 502])
        combinado = self.combinado.read_bytes()
        plan = [{'archivo': 'seleccion/Unificadas.pdf', 'facturas': [[1, 2], [3, 3]]}]
        preparado = envios.preparar(self.root, 'Cliente', [self.source], plan)
        envio = Path(preparado['envio'])
        self.assertEqual(preparado['nuevos'], 3)
        separacion, = preparado['pdf_separados']
        self.assertEqual(separacion['archivo_original'], 'seleccion/Unificadas.pdf')
        self.assertEqual(self.combinado.read_bytes(), combinado)
        self.assertEqual((envio / 'originales-pdf/seleccion/Unificadas.pdf').read_bytes(), combinado)
        partes = separacion['facturas']
        self.assertEqual([parte['paginas_originales'] for parte in partes], [[1, 2], [3, 3]])
        archivos = {'seleccion/Independiente.pdf': ('F-003', [501, 502]),
                    partes[0]['archivo']: ('F-001', [401, 402]), partes[1]['archivo']: ('F-002', [403])}
        ruta = Path(preparado['lote']) / 'extraccion.json'
        data = json.loads(ruta.read_text())
        self.assertEqual({f['archivo_original'] for f in data['facturas']}, archivos.keys())
        for factura in data['facturas']:
            numero, _ = archivos[factura['archivo_original']]
            base = int(numero[2:]) * 100
            factura.update(tipo_documento='factura', proveedor='Proveedor', nif_proveedor='B12345678',
                           numero_factura=numero, receptor='Cliente', fecha='2026-01-15', pais_proveedor='España',
                           concepto='Servicio', tipo_gasto='servicio', moneda='EUR', base_imponible=base,
                           importe_iva=base * 21 // 100, total=base * 121 // 100,
                           impuestos=[{'base': base, 'tipo': 21, 'cuota': base * 21 // 100}],
                           evidencias={k: {'pagina': 1, 'texto': numero} for k in envios.clientes.base.EVIDENCIAS})
        ruta.write_text(json.dumps(data))
        resultado = envios.completar(self.root, envio)
        self.assertEqual((resultado['entrada'], resultado['salida'], resultado['filas_excel']), (3, 3, 3))
        self.assertEqual(resultado['pdf_separados'], preparado['pdf_separados'])
        with ZipFile(resultado['zip']) as zip_file:
            excel = load_workbook(io.BytesIO(zip_file.read('Cliente/Facturas_Cliente.xlsx')))
            self.addCleanup(excel.close)
            sheet = excel['Facturas']
            por_numero = {row[5].value: row for row in sheet.iter_rows(min_row=6, max_row=8)}
            self.assertEqual(por_numero.keys(), {'F-001', 'F-002', 'F-003'})
            for numero, anchos in archivos.values():
                row = por_numero[numero]
                self.assertEqual(row[15].value, int(numero[2:]) * 100)
                original = 'Cliente/' + unquote(row[17].hyperlink.target)
                pdf = zip_file.read(original)
                paginas = PdfReader(io.BytesIO(pdf)).pages
                self.assertEqual([int(p.mediabox.width) for p in paginas], anchos)
                if numero == 'F-003':
                    self.assertEqual(pdf, independiente.read_bytes())
            self.assertEqual(sum(name.endswith('.pdf') for name in zip_file.namelist()), 3)

    def test_rechaza_rangos_que_pierden_o_repiten_paginas(self):
        for rangos in ([[1, 2], [2, 3]], [[1, 1], [3, 3]], [[1, 1], [2, 2]], [[1, 2], [3, 4]]):
            with self.subTest(rangos=rangos), self.assertRaisesRegex(ValueError, 'páginas|Rangos'):
                envios.preparar(self.root, 'Cliente', [self.combinado],
                                [{'archivo': 'Unificadas.pdf', 'facturas': rangos}])
        self.assertEqual(len(PdfReader(self.combinado).pages), 3)

    def test_no_abre_pdf_fuera_de_la_seleccion(self):
        with self.assertRaisesRegex(ValueError, 'ajeno al envío'):
            envios.preparar(self.root, 'Cliente', [self.combinado],
                            [{'archivo': '../Unificadas.pdf', 'facturas': [[1, 2], [3, 3]]}])


class EnviosIndependientes(unittest.TestCase):
    def test_mismo_cliente_dos_envios_no_acumulan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'proyecto';source=Path(tmp)/'seleccion';source.mkdir()
            (source/'uno.pdf').write_bytes(b'factura sintetica')
            (source/'dos.pdf').write_bytes(b'factura sintetica')
            config=root/'NO TOCAR/config';config.mkdir(parents=True)
            (config/'config.json').write_bytes((ROOT/'NO TOCAR/config/config.json').read_bytes())
            # Datos de una tanda antigua del mismo cliente: no deben leerse ni tocarse.
            old=root/'entrada/Cliente/antigua.pdf';old.parent.mkdir(parents=True);old.write_bytes(b'historial ajeno al envio')
            outputs=[]
            for _ in range(2):
                prepared=envios.preparar(root,'Cliente',[source])
                path=Path(prepared['lote'])/'extraccion.json';obj=json.loads(path.read_text())
                self.assertEqual(len(obj['facturas']),2)
                for f in obj['facturas']:
                    f.update(tipo_documento='factura',proveedor='Proveedor',nif_proveedor='B12345678',numero_factura='A-001',fecha='2026-10-15',receptor='Cliente',pais_proveedor='España',tipo_gasto='otro',concepto='Servicio',lineas_concepto=[{'descripcion':'Servicio','coste':100}],base_imponible=100,importe_iva=21,total=121,moneda='EUR',impuestos=[{'base':100,'tipo':21,'cuota':21}],ajustes=[],evidencias={k:{'pagina':1,'texto':'Sintético'} for k in envios.clientes.base.EVIDENCIAS})
                obj['facturas'][0].update(concepto='Licencia: 12 meses', duracion_licencia='12 meses',
                    lineas_concepto=[
                        {'descripcion':'Licencia: 12 meses', 'coste':40, 'base_imponible':40,
                         'partida':'OTROS GASTOS', 'duracion_licencia':'12 meses',
                         'evidencia':{'pagina':1,'texto':'Licencia: 12 meses 40 EUR'}},
                        {'descripcion':'Servicio', 'coste':60, 'base_imponible':60,
                         'partida':'COLABORADORAS', 'evidencia':{'pagina':1,'texto':'Servicio 60 EUR'}},
                    ])
                path.write_text(json.dumps(obj))
                out=envios.completar(root,prepared['envio']);outputs.append(out)
                self.assertEqual((out['entrada'],out['salida'],out['filas_excel'],out['duplicadas']),(2,2,2,1))
                self.assertTrue(Path(out['excel']).is_file())
                with ZipFile(out['zip']) as z:
                    self.assertEqual(len(z.namelist()),4)
                    desglose = json.loads(z.read('Cliente/lineas-facturas.json'))['facturas']
                    por_base = {item['base_reconciliada']: item for item in desglose}
                    self.assertEqual(len(desglose),2)
                    mixta = por_base[True]
                    self.assertIn('Cliente/' + mixta['archivo'], z.namelist())
                    self.assertEqual([(linea['base_eur'],linea['partida']) for linea in mixta['lineas']],
                                     [(40,'OTROS GASTOS'),(60,'COLABORADORAS')])
                    self.assertEqual(mixta['lineas'][0]['duracion_licencia'],'12 meses')
                    self.assertIsNone(por_base[False]['lineas'][0]['base_eur'])
                    excel_name = next(name for name in z.namelist() if name.endswith('.xlsx'))
                    wb = load_workbook(io.BytesIO(z.read(excel_name)))
                    sheet = wb['Facturas']
                    self.assertEqual(sheet.max_column,20)
                    self.assertEqual(sheet['T5'].value,'DURACIÓN DE LA LICENCIA')
                    self.assertEqual(sheet['T6'].value,'12 meses')
                    self.assertEqual(sheet['J6'].value,'Licencia: 12 meses')
                    self.assertIsNone(sheet['T7'].value)
                    self.assertEqual(sheet.tables['RegistroFacturas'].ref,'A5:T7')
                    wb.close()
                repeated=envios.completar(root,prepared['envio'])
                self.assertEqual(repeated['filas_excel'],2)
            self.assertNotEqual(outputs[0]['envio_id'],outputs[1]['envio_id'])
            self.assertTrue(all(Path(o['excel']).is_file() for o in outputs))
            self.assertEqual(old.read_bytes(),b'historial ajeno al envio')

    def test_cliente_invalido_no_crea_rutas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'NO TOCAR/config';p.mkdir(parents=True)
            (p/'config.json').write_bytes((ROOT/'NO TOCAR/config/config.json').read_bytes())
            with self.assertRaises(ValueError):envios.preparar(root,'../otro',[root])
