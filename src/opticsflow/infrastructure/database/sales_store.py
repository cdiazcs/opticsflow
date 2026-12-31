import json

from ...domain.sales import SaleConflict
from .purchase_store import PurchaseStore


def filters(q, detail=False):
    removed = "EXISTS (SELECT 1 FROM sale_removals r WHERE r.sale_id=s.id)"
    parts = [removed if q.get("status")=="DELETED" else "NOT "+removed]
    params = {}
    for k, expr in {
        "since": "s.issued>=",
        "until": "s.issued<=",
        "status": "s.status=",
        "branch": "s.branch=",
        "source": "s.source=",
    }.items():
        if q.get(k) and not (k=="status" and q[k]=="DELETED"):
            parts.append(expr + ":" + k)
            params[k] = q[k]
    if q.get("source") in ("LINKED", "UNLINKED"):
        parts.remove("s.source=:source")
        params.pop("source")
        linked = "(s.detail OR EXISTS (SELECT 1 FROM history_products h WHERE h.sale_id=s.id))"
        parts.append(("" if q["source"] == "LINKED" else "NOT ") + linked)
    attrs = []
    for k in ("brand", "model", "category", "code"):
        if q.get(k):
            attrs.append("i." + k + "=:" + k)
            params[k] = q[k]
    if attrs:
        condition = " AND ".join(attrs)
        parts.append(
            condition
            if detail
            else "EXISTS (SELECT 1 FROM sale_items i WHERE i.sale_id=s.id AND " + condition + ")"
        )
    return " AND ".join(parts) or "1=1", params


class SalesStore(PurchaseStore):
    def _add(self, table, values):
        cols = ",".join(values)
        params = ",".join(":" + k for k in values)
        if not self._one(
            f"INSERT INTO {table} ({cols}) VALUES ({params}) ON CONFLICT DO NOTHING RETURNING 1 AS ok",
            **values,
        ):
            raise SaleConflict("Documento o referencia ya registrados. Actualiza la revisión.")

    def find_sale(self, sale):
        if self._one("""SELECT id FROM sales WHERE branch=:branch AND doc_key=:doc_key
                     AND doc_type<>:doc_type AND (doc_type='' OR :doc_type='') LIMIT 1""",
                     **{k: sale[k] for k in ("branch", "doc_type", "doc_key")}):
            raise SaleConflict("Coincidencia con documento sin tipo. Concilia antes de continuar.")
        rows = self._query(
            """SELECT id,fingerprint,external_ref,branch,doc_type,doc_key FROM sales
            WHERE (branch=:branch AND doc_type=:doc_type AND doc_key=:doc_key) OR external_ref=:external_ref""",
            **{k: sale[k] for k in ("branch", "doc_type", "doc_key", "external_ref")},
        )
        if len(rows) > 1:
            raise SaleConflict("La referencia y el documento pertenecen a ventas distintas.")
        return rows[0] if rows else None

    def sales(self, q, page):
        where, params = filters(q)
        return self._query(
            f"""SELECT id,document,doc_type,branch,issued,status,source,total,paid,payment_status,
            refunded,total-paid AS balance,detail,(SELECT method FROM sale_notes WHERE sale_id=s.id) AS method FROM sales s WHERE {where}
            ORDER BY issued DESC,created DESC,id"""
            + (" LIMIT 25 OFFSET :offset" if page else ""),
            **({"offset": (page - 1) * 25} if page else {}),
            **params,
        )

    def sale(self, uid, lock=False):
        row = self._one(
            "SELECT * FROM sales WHERE id=:uid" + (self.lock_suffix if lock else ""), uid=uid
        )
        if not row:
            return None
        row.pop("fingerprint")
        if row["source"] == "HISTORICAL":
            entry = self._one("SELECT * FROM history_entries WHERE sale_id=:uid", uid=uid)
            if entry:
                row["original"] = json.loads(entry["payload"])
                row["documents"] = entry["documents"]
                row["associations"] = self._query(
                    "SELECT line_number,product_id FROM history_products WHERE sale_id=:uid", uid=uid
                )
        row.update(
            self._one(
                "SELECT method,customer,cancel_reason FROM sale_notes WHERE sale_id=:uid", uid=uid
            )
            or {}
        )
        row["balance"] = None if row["paid"] is None else row["total"] - row["paid"]
        row["items"] = self._query(
            "SELECT * FROM sale_items WHERE sale_id=:uid ORDER BY code", uid=uid
        )
        row["returns"] = self._query(
            """SELECT (SELECT reason FROM return_reasons WHERE return_id=r.id) AS reason,r.id,r.created,r.kind,r.amount,a.code,a.quantity,a.restock,a.movement_id
            FROM sale_returns r JOIN sale_return_items a ON a.return_id=r.id
            WHERE r.sale_id=:uid ORDER BY r.created,a.code""",
            uid=uid,
        )
        return row

    def add_sale(self, head, items):
        head = head.copy()
        self.check_period(head["branch"], head["issued"][:7], len(head["issued"]) == 7, True)
        if self.find_sale(head):
            raise SaleConflict("El documento ya se registró. Actualiza la revisión.")
        notes = head.pop("notes")
        self._add("sales", head)
        self._add("sale_notes", dict(notes, sale_id=head["id"], cancel_reason=""))
        for item in items:
            self._add("sale_items", dict(item, sale_id=head["id"], returned=0, refund=0))

    def cancel_note(self, uid, reason):
        self._query(
            """INSERT INTO sale_notes(sale_id,method,customer,cancel_reason) VALUES (:uid,'','',:reason)
            ON CONFLICT(sale_id) DO UPDATE SET cancel_reason=excluded.cancel_reason RETURNING sale_id""",
            uid=uid,
            reason=reason,
        )

    def sold(self, uid, code, mid):
        self._query(
            "UPDATE sale_items SET movement_id=:mid WHERE sale_id=:uid AND code=:code RETURNING code",
            uid=uid,
            code=code,
            mid=mid,
        )

    def sale_state(self, uid, status, refunded=0):
        self._query(
            "UPDATE sales SET status=:status,refunded=:amount WHERE id=:uid RETURNING id",
            uid=uid,
            status=status,
            amount=refunded,
        )

    def prior_return(self, uid, key):
        return self._one(
            "SELECT fingerprint FROM sale_returns WHERE sale_id=:uid AND request_key=:k",
            uid=uid,
            k=key,
        )

    def add_return(self, head, parts):
        self._add("sale_returns", head)
        for part in parts:
            self._add("sale_return_items", dict(part, return_id=head["id"]))
            self._query(
                """UPDATE sale_items SET returned=returned+:qty, refund=refund+:amount
                WHERE sale_id=:uid AND code=:code RETURNING code""",
                uid=head["sale_id"],
                code=part["code"],
                qty=part["quantity"],
                amount=part["amount"],
            )

    def import_history(self, page):
        rows = self._query(
            "SELECT *, (SELECT MAX(h.reversed_at) FROM history_entries h JOIN sales s ON s.id=h.sale_id WHERE s.batch_id=sales_imports.id) AS reversed_at FROM sales_imports ORDER BY created DESC LIMIT 25 OFFSET :offset",
            offset=(page - 1) * 25,
        )
        return [
            dict(r, summary=json.loads(r["summary"]), rotation=json.loads(r["rotation"]))
            for r in rows
        ]

    def record_import(self, data):
        self._add("sales_imports", data)

    def has_import(self, uid):
        return self._one("SELECT id FROM sales_imports WHERE id=:uid", uid=uid)

    def daily(self, q):
        where, params = filters(q, True)
        filtered = any(q.get(k) for k in ("brand", "model", "category", "code"))
        # Una fila por documento antes de sumar ingresos o cobros.
        sums = """SUM(i.quantity-i.returned) AS units,SUM(i.returned) AS returned,
            SUM(i.net-i.refund) AS line_net,SUM(i.cost*(i.quantity-i.returned)) AS costs,
            COUNT(CASE WHEN i.cost IS NULL AND i.quantity>i.returned THEN 1 END) AS missing_cost,
            SUM(i.net+i.discount) AS gross_lines,SUM(i.discount) AS discounts,SUM(i.refund) AS refunds"""
        gross, discount, refund, net, paid, due = (
            ("gross_lines", "discounts", "refunds", "line_net", "NULL", "NULL")
            if filtered
            else ("subtotal", "discount", "refunded", "total-refunded", "paid", "total-paid")
        )
        return self._query(
            f"""WITH docs AS (
            SELECT s.id,s.issued,s.tax,s.total,s.paid,s.discount,s.subtotal,s.refunded,s.detail,
            CASE WHEN h.sale_id IS NULL THEN 1 ELSE h.documents END AS identified,{sums}
            FROM sales s LEFT JOIN history_entries h ON h.sale_id=s.id LEFT JOIN sale_items i ON s.id=i.sale_id
            WHERE s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {where}
            GROUP BY s.id,s.issued,s.tax,s.total,s.paid,s.discount,s.subtotal,s.refunded,s.detail,h.sale_id,h.documents)
            SELECT issued,SUM(identified) AS documents,COUNT(*)-COUNT(identified) AS unidentified,
            COUNT(CASE WHEN detail AND missing_cost=0 THEN 1 END) AS covered,SUM({gross}) AS gross,SUM({discount}) AS discount,
            SUM({refund}) AS refunds,SUM({net}) AS net,SUM(units) AS units,SUM(returned) AS returned,
            SUM(line_net) AS line_net,SUM(costs) AS costs,SUM(CASE WHEN detail THEN missing_cost ELSE 1 END) AS missing_cost,
            COUNT(CASE WHEN NOT detail THEN 1 END) AS aggregated,COUNT(CASE WHEN tax IS NULL THEN 1 END) AS missing_tax,
            SUM(CASE WHEN paid IS NULL THEN 1 ELSE 0 END) AS missing_payment,
            SUM({paid if not filtered else "CAST(NULL AS BIGINT)"}) AS paid,
            SUM({due if not filtered else "CAST(NULL AS BIGINT)"}) AS due
            FROM docs GROUP BY issued ORDER BY issued""",
            **params,
        )

    def ranking(self, q, dimension):
        where, params = filters(q, True)
        group = {
            "price": "CASE WHEN i.price<10000 THEN '<100' WHEN i.price<30000 THEN '100–299' WHEN i.price<60000 THEN '300–599' ELSE '600+' END",
            **{
                k: "i." + k
                for k in (
                    "brand",
                    "model",
                    "code",
                    "color",
                    "size",
                    "category",
                    "material",
                    "supplier",
                )
            },
        }[dimension]
        identity = ", i.product_id" if dimension == "code" else ""
        return self._query(
            f"""SELECT {group} AS label{identity},SUM(i.quantity-i.returned) AS units,
            SUM(i.net-i.refund) AS revenue,SUM(i.cost*(i.quantity-i.returned)) AS costs,
            COUNT(CASE WHEN (i.cost IS NULL OR s.tax IS NULL) AND i.quantity>i.returned THEN 1 END) AS missing
            FROM sales s JOIN sale_items i ON i.sale_id=s.id
            WHERE s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {where}
            GROUP BY {group}{identity}""",
            **params,
        )

    def stock_facts(self, q):
        cond, params = filters({k: v for k, v in q.items() if k in ("branch", "source")})
        attrs = []
        for k, name in (
            ("brand", "marca"),
            ("model", "modelo"),
            ("category", "categoria"),
            ("code", "codigo"),
        ):
            if q.get(k):
                attrs.append(f"p.{name}=:{k}")
                params[k] = q[k]
        params.update({k: q[k] for k in ("d30", "d60", "d90", "start", "end", "lo", "hi")})
        return self._query(
            f"""WITH events AS (
            SELECT product_id,id,created_at,balance,kind,{self.movement_day} AS event_day,
            LEAD({self.movement_day},1,:hi) OVER(PARTITION BY product_id ORDER BY id) AS next_day,
            LEAD(created_at) OVER(PARTITION BY product_id ORDER BY id) AS next_at,
            ROW_NUMBER() OVER(PARTITION BY product_id ORDER BY id DESC) AS rn
            FROM movimientos), stock AS (
            SELECT product_id,MAX(CASE WHEN rn=1 THEN balance END) AS stock,
            MIN(CASE WHEN kind IN ('INITIAL_STOCK','PURCHASE','ADJUSTMENT_IN','RETURN_IN') THEN created_at END) AS first_in,
            MAX(created_at) AS last_move,MAX(CASE WHEN balance=0 THEN COALESCE(next_at,created_at) END) AS last_zero,
            SUM(CASE WHEN next_day>:lo AND event_day<:hi THEN balance *
                ((CASE WHEN next_day>:hi THEN :hi ELSE next_day END) -
                (CASE WHEN event_day<:lo THEN :lo ELSE event_day END)) ELSE 0 END) AS stock_days
            FROM events GROUP BY product_id), demand AS (
            SELECT i.product_id, MAX(s.issued) AS last_sale,
            SUM(CASE WHEN s.issued>=:d30 THEN i.quantity-i.returned ELSE 0 END) AS u30,
            SUM(CASE WHEN s.issued>=:d60 THEN i.quantity-i.returned ELSE 0 END) AS u60,
            SUM(CASE WHEN s.issued>=:d90 THEN i.quantity-i.returned ELSE 0 END) AS u90,
            SUM(CASE WHEN s.issued>=:start THEN i.quantity-i.returned ELSE 0 END) AS units,
            COUNT(DISTINCT CASE WHEN s.issued>=:start AND i.quantity>i.returned THEN s.issued END) AS selling_days
            FROM sale_items i JOIN sales s ON s.id=i.sale_id WHERE s.issued<=:end AND
            s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {cond} GROUP BY i.product_id),
            bought AS (SELECT a.product_id,t.name AS supplier,b.material,b.base,b.quantity,
            ROW_NUMBER() OVER(PARTITION BY a.product_id ORDER BY h.issued DESC,h.registered DESC,b.line_no DESC) AS rn
            FROM purchase_allocations a JOIN purchase_items b ON a.item_id=b.id JOIN purchases h ON b.purchase_id=h.id
            JOIN suppliers t ON t.id=h.supplier_id WHERE h.status='CONFIRMED')
            SELECT rc.code AS override_code,rc.cost AS override_cost,p.codigo AS code,p.marca AS brand,p.modelo AS model,p.color,p.talla AS size,
            p.categoria AS category,p.precio AS price,COALESCE(k.stock,(SELECT l.quantity FROM stock_lines l WHERE l.product_id=p.product_id AND l.quantity IS NOT NULL)) AS stock,
            (SELECT l.cost FROM stock_lines l JOIN stock_batches h ON h.id=l.batch WHERE l.product_id=p.product_id AND l.cost IS NOT NULL AND h.reversal IS NULL ORDER BY h.cutoff DESC,h.created DESC LIMIT 1) AS opening_cost,k.first_in,k.last_move,k.last_zero,k.stock_days,
            d.last_sale,d.u30,d.u60,d.u90,d.units,d.selling_days,b.supplier,b.material,b.base,b.quantity
            FROM productos p LEFT JOIN reference_costs rc ON rc.product_id=p.product_id LEFT JOIN stock k ON k.product_id=p.product_id LEFT JOIN demand d ON d.product_id=p.product_id
            LEFT JOIN bought b ON b.product_id=p.product_id AND b.rn=1 WHERE p.active AND {" AND ".join(attrs) or "1=1"}
            ORDER BY p.codigo""",
            **params,
        )

    def period_purchases(self, q):
        row = self._one(
            """SELECT SUM(total) AS amount FROM purchases WHERE status='CONFIRMED'
                 AND currency='PEN' AND issued BETWEEN :start AND :end""",
            start=q["since"],
            end=q["until"],
        )
        return row["amount"]

    def payment_mix(self, q):
        where, params = filters(q)
        return self._query(
            f"""SELECT COALESCE(NULLIF(n.method,''),'Sin informar') AS label,
            COUNT(*) AS documents FROM sales s LEFT JOIN sale_notes n ON n.sale_id=s.id
            WHERE length(s.issued)=10 AND s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {where}
            GROUP BY n.method ORDER BY documents DESC""",
            **params,
        )

    def check_period(self, branch, period, monthly, lock=False):
        if lock and self.lock_suffix:
            self._query("SELECT pg_advisory_xact_lock(hashtext(:key))", key=branch + period)
        condition = "length(issued)=10" if monthly else "length(issued)=7"
        if self._one(f"""SELECT id FROM sales WHERE branch=:branch AND substr(issued,1,7)=:period
                AND status<>'CANCELLED' AND {condition} LIMIT 1""", branch=branch, period=period):
            raise SaleConflict("Ya hay ventas detalladas o un resumen para esta sede y mes.")

    def add_history(self, entry):
        values = entry.copy()
        links = values.pop("links", {})
        self._add("history_entries", values)
        for line, pid in links.items():
            self._add("history_products", dict(sale_id=entry["sale_id"], line_number=line, product_id=pid))

    def historical_batch(self, uid, lock=False):
        return self._query("""SELECT s.id,s.status,s.doc_key,s.external_ref,h.payload,h.reversed_at
            FROM sales s LEFT JOIN history_entries h ON s.id=h.sale_id
            WHERE s.batch_id=:uid AND s.source='HISTORICAL' ORDER BY s.id"""
            + (" FOR UPDATE OF s" if lock and self.lock_suffix else ""), uid=uid)

    def reverse_history(self, uid, timestamp):
        rows = [r for r in self.historical_batch(uid, True) if not self.sale_removed(r["id"])]
        if not rows or any(r["status"] != "CONFIRMED" for r in rows):
            raise SaleConflict("El lote no es histórico o ya fue revertido.")
        for r in rows:
            if not r["payload"]:
                self.add_history(dict(sale_id=r["id"], payload=json.dumps(r)))
            self._query("UPDATE history_entries SET reversed_at=:ts WHERE sale_id=:id RETURNING sale_id",
                        ts=timestamp, id=r["id"])
            self._query("""UPDATE sales SET status='CANCELLED',doc_key='!'||id,external_ref=NULL
                        WHERE id=:id RETURNING id""", id=r["id"])
            self.cancel_note(r["id"], "Reversión de lote " + uid)
        return dict(reversed=len(rows), reversed_at=timestamp)

    def customer_mix(self, q):
        where, params = filters(q)
        return self._query(f"""SELECT n.customer AS label, SUM(s.total-s.refunded) AS revenue,
            COUNT(*) AS documents FROM sales s JOIN sale_notes n ON n.sale_id=s.id
            WHERE s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED')
            AND n.customer<>'' AND {where} GROUP BY n.customer ORDER BY revenue DESC LIMIT 20""", **params)

    def edits(self, uid):
        return self._query("SELECT * FROM sale_edits WHERE sale_id=:uid ORDER BY created,id", uid=uid)

    def replace_sale(self, uid, head, items, audit):
        self._add("sale_edits", audit)
        fields = ("detail", "issued", "subtotal", "discount", "tax", "total", "paid", "payment_status")
        self._query("UPDATE sales SET " + ",".join(k+"=:"+k for k in fields) +
                    ",fingerprint=:fingerprint WHERE id=:uid RETURNING id",
                    uid=uid, fingerprint=audit["id"], **{k:head[k] for k in fields})
        self._query("UPDATE sale_notes SET customer=:customer,method=:method WHERE sale_id=:uid RETURNING sale_id",
                    uid=uid, **head["notes"])
        self._query("DELETE FROM sale_items WHERE sale_id=:uid RETURNING sale_id", uid=uid)
        for item in items:
            self._add("sale_items", dict(item, sale_id=uid, returned=0, refund=0))

    def sale_removed(self, uid):
        return self._one("SELECT * FROM sale_removals WHERE sale_id=:uid", uid=uid)

    def sale_stock(self, uid):
        events = self._query("""SELECT m.* FROM movimientos m WHERE
            m.id IN (SELECT movement_id FROM sale_items WHERE sale_id=:uid)
            OR m.id IN (SELECT i.movement_id FROM sale_return_items i
                       JOIN sale_returns r ON r.id=i.return_id WHERE r.sale_id=:uid)""", uid=uid)
        ids = {r["id"] for r in events}
        for edit in self.edits(uid):
            for mid in json.loads(edit["movements"]):
                if mid not in ids:
                    events.extend(self._query("SELECT * FROM movimientos WHERE id=:mid",mid=mid))
                    ids.add(mid)
        balances = {}
        for event in events:
            pid = event["product_id"]
            balances[pid] = balances.get(pid,0) + (event["quantity"] if event["kind"]=="SALE" else -event["quantity"])
        # Las devoluciones sin reposición ya fueron resueltas físicamente.
        for part in self._query("""SELECT i.product_id,i.quantity FROM sale_return_items i
                JOIN sale_returns r ON r.id=i.return_id WHERE r.sale_id=:uid AND NOT i.restock""",uid=uid):
            balances[part["product_id"]] = balances.get(part["product_id"],0)-part["quantity"]
        return {pid:qty for pid,qty in balances.items() if qty>0}

    def remove_sale(self, record):
        self._add("sale_removals", record)
        self.sale_state(record["sale_id"],"CANCELLED")

    def supersede_history(self, previous, successor):
        from ...application.sales import now, signature
        from uuid import uuid4
        current=self.sale(previous["id"],True)
        if current!=previous:
            raise SaleConflict("La venta cambió durante la importación. Revisa otra vez.")
        self._add("sale_edits",dict(id=str(uuid4()),sale_id=previous["id"],created=now(),
                  reason="Nueva versión por importación",before_data=signature(previous),
                  after_data=signature(dict(successor=successor)),movements="[]",actor=None))
        self._query("""UPDATE sales SET status='CANCELLED',doc_key='!'||id,external_ref=NULL
                    WHERE id=:uid RETURNING id""",uid=previous["id"])
        if not self.sale_removed(previous["id"]):
            self._add("sale_removals",dict(sale_id=previous["id"],created=now(),
                      reason="Reemplazada por "+successor,snapshot=signature(previous),movements="[]"))
