from pathlib import Path
import sys, os, json, base64, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor'))
from catalogo import abrir,guardar,excel,validar
from etiquetas import svg,pdf,zpl

DATA=Path(os.getenv('FML_DATA',ROOT/'datos'))
TOKEN=secrets.token_hex(24)

class API(BaseHTTPRequestHandler):
    def send(self,data,mime='application/json',status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get('Host','').split(':')[0] in ('localhost','127.0.0.1')

    def do_GET(self):
        if not self.allowed() or self.path!='/':
            return self.send_error(404)
        self.send((ROOT/'web/index.html').read_bytes().replace(b'__TOKEN__',TOKEN.encode()),'text/html; charset=utf-8')

    def do_POST(self):
        if not self.allowed() or self.headers.get('X-FML')!=TOKEN:
            return self.send_error(403)
        db=abrir(DATA/'fml.sqlite')
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<12000000: raise ValueError('Carga demasiado grande.')
            d=json.loads(self.rfile.read(size))
            if self.path=='/listar':
                return self.send([dict(r) for r in db.execute('SELECT * FROM productos ORDER BY rowid DESC')])
            if self.path=='/guardar':
                return self.send(guardar(db,d))
            if self.path=='/excel':
                return self.send(excel(base64.b64decode(d['data']),d['name'],d.get('sheet')))
            if self.path=='/vista':
                return self.send(svg(validar(d)))
            if self.path in ('/pdf','/zpl'):
                items=[]
                for code,n in d.items():
                    row=db.execute('SELECT * FROM productos WHERE codigo=?',(code,)).fetchone()
                    if not row or type(n)!=int or n<1: raise ValueError('Selección inválida.')
                    items.append((row,n))
                if not 1<=sum(n for r,n in items)<=500:
                    raise ValueError('Selecciona de 1 a 500 etiquetas por lote.')
                if self.path=='/pdf': return self.send(pdf(items),'application/pdf')
                return self.send(b''.join(zpl(r,n) for r,n in items),'application/octet-stream')
            self.send_error(404)
        except ValueError as e:
            self.send(str(e),status=400)
        except Exception:
            self.send('Revisa el libro, la hoja seleccionada y los permisos de datos.',status=400)
        finally:
            db.close()

if __name__=='__main__':
    DATA.mkdir(exist_ok=True,parents=True)
    print('Optics Labels · Docker localhost:8766 · Python localhost:8765',flush=True)
    ThreadingHTTPServer((os.getenv('FML_BIND','127.0.0.1'),8765),API).serve_forever()
