import io
import zipfile
from struct import error as StructError
from xml.etree.ElementTree import ParseError

from ...domain.products import FIELDS, clean


def leer_libro(raw: bytes, name: str, sheet: str | None = None, *, metadata: bool = False) -> list:
    from defusedxml.common import DefusedXmlException
    from xlrd.biffh import XLRDError

    try:
        return excel(raw, name, sheet, metadata=metadata)
    except (zipfile.BadZipFile, KeyError, XLRDError, ParseError, DefusedXmlException, StructError) as error:
        raise ValueError("Revisa el libro y la hoja seleccionada.") from error


def excel(raw: bytes, name: str, sheet: str | None = None, *, metadata: bool = False) -> list:
    if name.lower().endswith('.xls'):
        import xlrd
        wb=xlrd.open_workbook(file_contents=raw,on_demand=True)
        names=wb.sheet_names()
        try:
            if sheet is None:
                return names
            s = wb.sheet_by_name(sheet)
            return _filas((s.row_values(i) for i in range(s.nrows)), sheet, metadata)
        finally:
            wb.release_resources()
    else:
        from openpyxl import load_workbook
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>60000000:
                raise ValueError('Libro demasiado grande.')
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            if sheet is None:
                return wb.sheetnames
            return _filas(wb[sheet].iter_rows(values_only=True, max_col=60), sheet, metadata)
        finally:
            wb.close()


def _filas(source, sheet, metadata):
    result=[]
    h=None
    for num,line in enumerate(source,1):
        if num>10000: raise ValueError('Máximo 10000 filas por hoja.')
        a=list(map(clean,line))
        if h is None:
            if 'MARCA' in a and 'MODELO' in a: h=a
            continue
        d=dict(zip(h,a))
        if not (d.get('MARCA') or d.get('MODELO') or (metadata and any(a))): continue
        code=d.get('CODIGO') or d.get('CÓDIGO','')
        if code.isdigit() and len(code)<8: code=code.zfill(8)
        categoria=d.get('CATEGORIA') or d.get('CATEGORÍA','')
        if not categoria and 'PVENTA' in h:
            tokens=d.get('DESCRIPCION','').split()
            if len(tokens)>2 and tokens[2] in {'MUJER','HOMBRE','NIÑA','NIÑO','UNISEX'}:
                categoria=tokens[2]
        row = dict(zip(FIELDS,[code,categoria,d.get('MARCA',''),d.get('MODELO',''),d.get('COLOR') or d.get('CARACTERISTICA',''),d.get('TALLA',''),d.get('VENTA') or d.get('PRECIO') or d.get('PVENTA',''),d.get('COPIAS') or d.get('CANT.') or '1']))
        result.append(dict(sheet=sheet, row=num, product=row) if metadata else row)
    if not result: raise ValueError('Elige una hoja con MARCA y MODELO.')
    return result
