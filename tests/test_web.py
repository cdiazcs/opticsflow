import unittest,io
import app
import openpyxl
from catalogo import abrir,guardar,validar,excel
from etiquetas import barras,pdf,zpl,svg

R=dict(codigo='00009001',categoria='MUJER',marca='DEMOFRAME',modelo='DF100/C1',color='AZUL',talla='53/22/145',precio='100',copias='2')

class Pruebas(unittest.TestCase):
    def setUp(self):
        self.db=abrir(':memory:')
        self.addCleanup(self.db.close)

    def test_repetido(self):
        self.assertEqual(guardar(self.db,[R,R]),1)
        self.assertEqual(guardar(self.db,[R]),0)

    def test_lote_atomico(self):
        with self.assertRaises(ValueError):
            guardar(self.db,[R,dict(R,modelo='OTRO')])
        self.assertEqual(self.db.execute('select count(*) from productos').fetchone()[0],0)

    def test_variante(self):
        with self.assertRaises(ValueError):
            guardar(self.db,[R,dict(R,marca='Demo Frame',codigo='00009002')])

    def test_campos(self):
        for change in [dict(codigo='123'),dict(precio='-10'),dict(copias='0'),dict(precio='NaN')]:
            with self.assertRaises(ValueError):validar(dict(R,**change))

    def test_codigo(self):
        a=list(barras(R['codigo']))
        self.assertEqual(len(a),22)
        self.assertEqual(sum(a[-1])-314,158)

    def test_exportar(self):
        r=validar(R)
        self.assertEqual(pdf([(r,2)]).count(b'/Type /Page '),2)
        self.assertIn(b'^PQ2^XZ',zpl(r,2))
        self.assertIn('00009001',svg(r))

    def test_excel(self):
        w=openpyxl.Workbook()
        w.active.append(['CODIGO','CATEGORIA','MARCA','MODELO','VENTA','STOCK'])
        w.active.append([9001,'MUJER','DEMOFRAME','DF100/C1',100,2])
        b=io.BytesIO()
        w.save(b)
        row=excel(b.getvalue(),'prueba.xlsx','Sheet')[0]
        self.assertEqual(row['codigo'],'00009001')
        self.assertEqual(row['copias'],'1')  # STOCK expresa unidades físicas.

    def test_texto_largo(self):
        with self.assertRaises(ValueError):svg(validar(dict(R,modelo='A'*50)))
