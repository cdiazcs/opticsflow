import io, re, sqlite3, zipfile
from decimal import Decimal, InvalidOperation

FIELDS='codigo categoria marca modelo color talla precio copias'.split()

def clean(x):
    if isinstance(x,float) and x.is_integer():
        return str(int(x))
    return ' '.join(str(x if x is not None else '').upper().split())

def validar(row):
    r={k:clean(row.get(k)) for k in FIELDS}
    if not all(r[k] for k in ['categoria','marca','modelo']):
        raise ValueError('Completa categoría, marca y modelo.')
    if not re.fullmatch('[0-9]{8}',r['codigo']):
        raise ValueError('Confirma el código oficial de ocho dígitos.')
    if not r['copias'].isdigit() or not 1<=int(r['copias'])<=500:
        raise ValueError('Usa de 1 a 500 copias.')
    try:
        v=Decimal(r['precio'].replace(',','.'))
        if not v.is_finite() or not 0<v<1000000 or v!=v.quantize(Decimal('.01')):
            raise ValueError
    except (ValueError,InvalidOperation):
        raise ValueError('Revisa el precio de venta. Usa hasta dos decimales.')
    r['precio']=f'{v:.2f}'
    for t in r.values():
        if len(t)>160 or not t.isprintable() and t:
            raise ValueError('Texto inválido o demasiado largo.')
        t.encode('cp1252')
    return r

def abrir(path):
    db=sqlite3.connect(path)
    db.row_factory=sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS productos(codigo TEXT PRIMARY KEY, categoria TEXT, marca TEXT, modelo TEXT, color TEXT, talla TEXT, precio TEXT, copias TEXT, variante TEXT UNIQUE NOT NULL)')
    return db

def guardar(db,rows):
    if not rows or len(rows)>5000:
        raise ValueError('Selecciona de 1 a 5000 filas.')
    added=0
    with db:
        db.execute('BEGIN IMMEDIATE')
        for i,row in enumerate(rows,1):
            try:
                r=validar(row)
                key='|'.join(r[k].replace(' ','') for k in ('marca','modelo','color','talla'))
                old=db.execute('SELECT * FROM productos WHERE codigo=? OR variante=?',(r['codigo'],key)).fetchall()
                if old:
                    if len(old)==1 and all(old[0][k]==r[k] for k in FIELDS if k!='copias'):
                        continue
                    raise ValueError('Conflicto con '+old[0]['codigo']+' · '+old[0]['marca']+' '+old[0]['modelo']+'. Verifica variante, categoría y precio.')
                db.execute('INSERT INTO productos VALUES(?,?,?,?,?,?,?,?,?)',(*r.values(),key))
                added+=1
            except ValueError as e:
                raise ValueError(f'Fila seleccionada {i}: {e}') from e
    return added

def excel(raw,name,sheet=None):
    if name.lower().endswith('.xls'):
        import xlrd
        wb=xlrd.open_workbook(file_contents=raw,on_demand=True)
        names=wb.sheet_names()
        if sheet is None: return names
        s=wb.sheet_by_name(sheet)
        source=(s.row_values(i) for i in range(s.nrows))
    else:
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>60000000:
                raise ValueError('Libro demasiado grande.')
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        if sheet is None: return wb.sheetnames
        source=wb[sheet].iter_rows(values_only=True,max_col=60)
    result=[]
    h=None
    for num,line in enumerate(source,1):
        if num>10000: raise ValueError('Máximo 10000 filas por hoja.')
        a=list(map(clean,line))
        if h is None:
            if 'MARCA' in a and 'MODELO' in a: h=a
            continue
        d=dict(zip(h,a))
        if not (d.get('MARCA') or d.get('MODELO')): continue
        code=d.get('CODIGO') or d.get('CÓDIGO','')
        if code.isdigit() and len(code)<8: code=code.zfill(8)
        categoria=d.get('CATEGORIA') or d.get('CATEGORÍA','')
        if not categoria and 'PVENTA' in h:
            tokens=d.get('DESCRIPCION','').split()
            if len(tokens)>2 and tokens[2] in {'MUJER','HOMBRE','NIÑA','NIÑO','UNISEX'}:
                categoria=tokens[2]
        result.append(dict(zip(FIELDS,[code,categoria,d.get('MARCA',''),d.get('MODELO',''),d.get('COLOR') or d.get('CARACTERISTICA',''),d.get('TALLA',''),d.get('VENTA') or d.get('PRECIO') or d.get('PVENTA',''),d.get('CANT.') or d.get('STOCK') or '1'])))
    if not result: raise ValueError('Elige una hoja con MARCA y MODELO.')
    return result
