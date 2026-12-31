"""SQL compartido. El adaptador de cada motor mantiene la transacción."""

import json
from datetime import datetime, timezone
from uuid import uuid4

from ...domain.purchases import PurchaseConflict


class PurchaseStore:
    lock_suffix = ""

    def _one(self, sql, **params):
        rows = self._query(sql, **params)
        return rows[0] if rows else None

    def _insert(self, table, values, *, unique=False):
        # Los nombres de columna proceden de los contratos internos, nunca de claves libres.
        sql = (
            f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join(':' + k for k in values)})"
        )
        if unique:
            sql += " ON CONFLICT DO NOTHING"
        if not self._one(sql + " RETURNING 1 AS saved", **values):
            raise PurchaseConflict("Ya existe el proveedor o el documento.")

    def suppliers(self, page, q):
        return self._query(
            """SELECT * FROM suppliers WHERE ruc LIKE :q OR upper(name) LIKE :q
            ORDER BY name,id LIMIT 25 OFFSET :start""",
            q="%" + q.upper() + "%",
            start=(page - 1) * 25,
        )

    def supplier(self, uid, lock=False):
        return self._one(
            "SELECT * FROM suppliers WHERE id=:uid" + (self.lock_suffix if lock else ""), uid=uid
        )

    def save_supplier(self, data, uid=None):
        if uid:
            self._query(
                """UPDATE suppliers SET name=:name,trade_name=:trade_name,
                contact=:contact,active=:active WHERE id=:uid RETURNING id""",
                uid=uid,
                **data,
            )
        else:
            uid = str(uuid4())
            self._insert("suppliers", dict(id=uid, **data), unique=True)
        return self.supplier(uid)

    def purchases(self, page, supplier_id="", status="", since="", until=""):
        filters, params = [], {}
        for key, expr, value in (
            ("supplier_id", "p.supplier_id=", supplier_id),
            ("status", "p.status=", status),
            ("since", "p.issued>=", since),
            ("until", "p.issued<=", until),
        ):
            if value:
                filters.append(expr + ":" + key)
                params[key] = value
        sql = """SELECT p.id,p.series,p.number,p.doc_type,p.issued,p.status,p.total,p.units,p.currency,
                 s.name AS supplier FROM purchases p JOIN suppliers s ON s.id=p.supplier_id"""
        if filters:
            sql += " WHERE " + " AND ".join(filters)
        return self._query(
            sql + " ORDER BY p.registered DESC,p.id LIMIT 25 OFFSET :start",
            start=(page - 1) * 25,
            **params,
        )

    def purchase(self, uid, lock=False):
        row = self._one(
            "SELECT * FROM purchases WHERE id=:uid" + (self.lock_suffix if lock else ""), uid=uid
        )
        if not row:
            return None
        document=json.loads(row["document"])
        if not lock:
            document.pop("_identities",None)
        return dict(
            document,
            id=uid,
            version=row["version"],
            status=row["status"],
            registered=row["registered"],
            supplier=self.supplier(row["supplier_id"]),
        )

    def duplicate(self, supplier_id, doc_type, series, serial_key):
        return self._one(
            """SELECT id FROM purchases WHERE supplier_id=:s AND doc_type=:d
            AND series=:a AND serial_key=:b""",
            s=supplier_id,
            d=doc_type,
            a=series,
            b=serial_key,
        )

    def save_purchase(self, data, key, status, count, uid=None):
        cols = "supplier_id doc_type series number issued due currency payment subtotal discount tax total".split()
        values = {k: data[k] for k in cols}
        values.update(
            serial_key=key,
            document=json.dumps(data, ensure_ascii=False),
            status=status,
            units=count,
        )
        if uid:
            updates = ",".join(f"{k}=:{k}" for k in values)
            self._query(
                f"UPDATE purchases SET {updates},version=version+1 WHERE id=:uid RETURNING id",
                uid=uid,
                **values,
            )
        else:
            uid = str(uuid4())
            self._insert(
                "purchases",
                dict(values, id=uid, version=1, registered=datetime.now(timezone.utc).isoformat()),
                unique=True,
            )
            self._insert(
                "invoice_imports",
                dict(
                    purchase_id=uid,
                    source=data["source"],
                    snapshot=json.dumps(data["trace"], ensure_ascii=False),
                ),
            )
        return self.purchase(uid)

    def transition(self, uid, state):
        self._query(
            "UPDATE purchases SET status=:state,version=version+1 WHERE id=:uid RETURNING id",
            state=state,
            uid=uid,
        )
        return self.purchase(uid)

    def save_details(self, uid, items, movements):
        cols = "sku brand model color size material description quantity cost base discount basis".split()
        for index, item in enumerate(items, 1):
            iid = str(uuid4())
            values = {k: item[k] for k in cols}
            self._insert(
                "purchase_items",
                dict(
                    values,
                    id=iid,
                    purchase_id=uid,
                    line_no=index,
                    tax=item["tax"] or None,
                    gross=item["gross"] or None,
                    match_status="REVIEWED",
                ),
            )
            for part in item["allocations"]:
                self._insert(
                    "purchase_allocations",
                    dict(part,product_id=self.get(part["code"])["product_id"], item_id=iid, movement_id=movements[part["code"]]),
                )

    def reverse_details(self, uid, movements):
        for code, mid in movements.items():
            self._query(
                """UPDATE purchase_allocations SET reversal_id=:mid WHERE code=:code
                AND item_id IN (SELECT id FROM purchase_items WHERE purchase_id=:uid) RETURNING code""",
                mid=mid,
                code=code,
                uid=uid,
            )

    def matching_data(self, supplier):
        products = self._query("SELECT codigo,marca,modelo,color,talla FROM productos WHERE active")
        history = self._query(
            """SELECT DISTINCT i.sku,i.brand,a.code,p.marca FROM purchase_items i
            JOIN purchases b ON b.id=i.purchase_id JOIN purchase_allocations a ON a.item_id=i.id
            JOIN productos p ON p.product_id=a.product_id WHERE b.status='CONFIRMED' AND b.supplier_id=:uid
            AND p.active""",
            uid=supplier,
        )
        return products, history

    def purchase_metrics(self, month):
        with self.snapshot():
            stats = self._one(
                """SELECT COUNT(*) AS purchases,COALESCE(SUM(units),0) AS units,
                COALESCE(SUM(total),0) AS amount FROM purchases
                WHERE status='CONFIRMED' AND substr(issued,1,7)=:month""",
                month=month,
            )
            stats["suppliers"] = self._one("SELECT COUNT(*) AS n FROM suppliers")["n"]
            stats["states"] = {
                r["status"]: r["n"]
                for r in self._query("SELECT status,COUNT(*) AS n FROM purchases GROUP BY status")
            }
            stats["monthly"] = (
                self._query("""SELECT substr(issued,1,7) AS period,SUM(total) AS amount
                FROM purchases WHERE status='CONFIRMED' GROUP BY substr(issued,1,7)
                ORDER BY period DESC LIMIT 12""")
            )
            stats["by_supplier"] = self._query("""SELECT s.name,COUNT(*) AS n,SUM(p.total) AS amount
                FROM purchases p JOIN suppliers s ON s.id=p.supplier_id WHERE p.status='CONFIRMED'
                GROUP BY s.id,s.name ORDER BY amount DESC LIMIT 8""")
            return dict(stats, latest=self.purchases(1)[:5], month=month)
