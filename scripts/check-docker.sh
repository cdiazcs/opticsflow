#!/usr/bin/env bash
# Disposable project, loopback port allocated by Docker and a fresh volume.
set -euo pipefail
cd "$(dirname "$0")/.."
export FML_HOST_PORT=0
project="opticsflow-check-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
compose() {
    docker compose --profile api -f compose.yaml -p "$project" "$@"
}

compose config --quiet
docker info >/dev/null
trap 'compose down --volumes --rmi local' EXIT
compose build etiquetas
compose up --no-build --wait --wait-timeout 60 etiquetas
address=$(compose port etiquetas 8765)
curl --fail --silent --show-error --max-time 5 "http://$address/" | grep -F 'id=entry' >/dev/null

# Check the actual image and write only to a disposable probe database.
compose exec -T etiquetas python -BS - <<'PY'
import os
import sys
import sqlite3
from pathlib import Path

import app
import catalogo
import etiquetas
import defusedxml
import et_xmlfile
import openpyxl
import xlrd

assert sys.version_info[:2] == (3, 12)
assert os.getuid() == os.getgid() == 10001
assert app.DATA == Path("/app/datos")
with sqlite3.connect(app.DATA / "probe.sqlite") as db:
    db.execute("CREATE TABLE probe (value INTEGER)")
    db.execute("INSERT INTO probe VALUES (42)")
db.close()
PY

compose up --no-build --force-recreate --wait --wait-timeout 60 etiquetas
compose exec -T etiquetas python -BS - <<'PY'
import sqlite3
db = sqlite3.connect("file:/app/datos/probe.sqlite?mode=ro", uri=True)
assert db.execute("SELECT value FROM probe").fetchall() == [(42,)]
db.close()
PY
echo "Container, HTTP and SQLite persistence checks passed."

export OPTICSFLOW_PORT=0 OPTICSFLOW_TOKEN=""
compose build api
compose up --no-build --wait --wait-timeout 60 api
api_address=$(compose port api 8000)
curl -fsS --max-time 5 "http://$api_address/health/ready"
compose exec -T api python -B - <<'PY'
import io
import json
import os
from urllib.request import Request, urlopen
from openpyxl import Workbook

assert os.getuid() == 10001
root = "http://127.0.0.1:8000"
with urlopen(root + "/session", timeout=5) as response:
    token = json.load(response)["token"]

def post(path, data, mime="application/json"):
    req = Request(root + "/api/v1/" + path, data,
                  {"X-FML": token, "Content-Type": mime})
    with urlopen(req, timeout=10) as response:
        return response.read()

book = Workbook()
book.active.append(["CODIGO", "CATEGORIA", "MARCA", "MODELO", "PRECIO"])
book.active.append([7, "UNISEX", "DEMO", "M1", 12])
buf = io.BytesIO()
book.save(buf)
book.close()
body = (b'--demo\r\nContent-Disposition: form-data; name="sheet"\r\n\r\nSheet\r\n'
        b'--demo\r\nContent-Disposition: form-data; name="file"; filename="demo.xlsx"\r\n\r\n'
        + buf.getvalue() + b'\r\n--demo--\r\n')
rows = json.loads(post("imports/excel/preview", body, "multipart/form-data; boundary=demo"))["rows"]
assert json.loads(post("imports/excel/confirm", json.dumps({"rows": rows}).encode()))["summary"]["new"] == 1
for fmt, signature in (("pdf", b"%PDF"), ("zpl", b"^XA")):
    assert post("labels/" + fmt, b'{"copies":{"00000007":1}}').startswith(signature)
PY
compose up --no-build --force-recreate --wait --wait-timeout 60 api
compose exec -T api python -B - <<'PY'
import sqlite3
db = sqlite3.connect("file:/app/api-data/catalog-api.sqlite?mode=ro", uri=True)
assert db.execute("SELECT codigo FROM productos").fetchall() == [("00000007",)]
db.close()
PY
