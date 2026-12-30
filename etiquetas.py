"""Original v1. Coordenadas en puntos de la LK-B24, 8 por mm."""
from html import escape
import re, unicodedata

# Anchos alternos de barras y espacios del alfabeto Code 128.
P = """212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112""".split()

def barras(c):
    if not re.fullmatch('[0-9]{8}', c):
        raise ValueError('Usa ocho dígitos del sistema de ventas.')
    nums = [int(c[i:i+2]) for i in range(0,8,2)]
    check = (105 + sum(i*n for i,n in enumerate(nums,1))) % 103
    x = 314
    for n in [105,*nums,check,106]:
        for j,w in enumerate(P[n]):
            if j%2 == 0:
                yield x,2*int(w)
            x += 2*int(w)

def textos(r):
    for i,k in enumerate(('categoria','marca','modelo','precio')):
        s = r[k] if k!='precio' else 'S/ '+r[k]
        size = min(19 if i==0 else 18, int(252/(.6*len(s))))
        if size < 11:
            raise ValueError('Acorta el campo '+k+' para evitar recortes.')
        yield 22, 27+i*24,size,s,i==0
    yield 302,27,19,'OPTICA DEMO',False
    yield 347,105,19,r['codigo'],False

def svg(r):
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 507 124" font-family="Courier New,monospace">']
    for x,y,z,t,b in textos(r):
        parts.append(f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{700 if b else 400}">{escape(t)}</text>')
    parts.extend(f'<rect x="{x}" y="36" width="{w}" height="44"/>' for x,w in barras(r['codigo']))
    return ''.join(parts)+'</svg>'

def zpl(r,n):
    out=['^XA^PW507^LL124^LH0,0']
    for x,y,z,s,b in textos(r):
        s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode()
        if any(c in s for c in '^~') or not s.strip():
            raise ValueError('Texto incompatible con ZPL. Usa PDF.')
        out.append(f'^FO{x},{y-z+2}^A0N,{z},{min(z,245//len(s))}^FD{s}^FS')
    for x,w in barras(r['codigo']):
        out.append(f'^FO{x},36^GB{w},44,{w},B,0^FS')
    return ('\n'.join(out)+f'\n^PQ{n}^XZ\n').encode('ascii')

def pdf(items):
    # Un contenido vectorial por variante, una página por copia.
    objects=[b'','','<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>',
             '<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold /Encoding /WinAnsiEncoding >>']
    pages=[]
    for r,n in items:
        cmds=['q .354330709 0 0 .354330709 0 0 cm']
        for x,y,z,s,b in textos(r):
            h=s.encode('cp1252').hex()
            cmds.append(f'BT /F{int(b)} {z} Tf {x} {124-y} Td <{h}> Tj ET')
        cmds.extend(f'{x} 44 {w} 44 re f' for x,w in barras(r['codigo']))
        stream='\n'.join(cmds)+'\nQ\n'
        objects.append(f'<< /Length {len(stream)} >>\nstream\n{stream}endstream')
        ref=len(objects)
        for _ in range(n):
            objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 179.716535 43.937008] /Resources << /Font << /F0 3 0 R /F1 4 0 R >> >> /Contents {ref} 0 R >>')
            pages.append(f'{len(objects)} 0 R')
    objects[0]='<< /Type /Catalog /Pages 2 0 R >>'
    objects[1]=f'<< /Type /Pages /Count {len(pages)} /Kids [{" ".join(pages)}] >>'
    buf=bytearray(b'%PDF-1.4\n')
    offsets=['0000000000 65535 f ']
    for i,obj in enumerate(objects,1):
        offsets.append(f'{len(buf):010} 00000 n ')
        buf.extend(f'{i} 0 obj\n{obj}\nendobj\n'.encode())
    start=len(buf)
    buf.extend(('xref\n0 '+str(len(offsets))+'\n'+'\n'.join(offsets)+f'\ntrailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n').encode())
    return bytes(buf)
