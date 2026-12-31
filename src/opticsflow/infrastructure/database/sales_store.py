import json

from ...domain.sales import SaleConflict
from .purchase_store import PurchaseStore


def filters(q, detail=False):
    parts = []
    params = {}
    for k, expr in {
        "since": "s.issued>=",
        "until": "s.issued<=",
        "status": "s.status=",
        "branch": "s.branch=",
        "source": "s.source=",
    }.items():
        if q.get(k):
            parts.append(expr + ":" + k)
            params[k] = q[k]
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
            "SELECT * FROM sales_imports ORDER BY created DESC LIMIT 25 OFFSET :offset",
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
            SELECT s.id,s.issued,s.tax,s.total,s.paid,s.discount,s.subtotal,s.refunded,s.detail,{sums}
            FROM sales s LEFT JOIN sale_items i ON s.id=i.sale_id
            WHERE s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {where}
            GROUP BY s.id,s.issued,s.tax,s.total,s.paid,s.discount,s.subtotal,s.refunded,s.detail)
            SELECT issued,COUNT(*) AS documents,SUM({gross}) AS gross,SUM({discount}) AS discount,
            SUM({refund}) AS refunds,SUM({net}) AS net,SUM(units) AS units,SUM(returned) AS returned,
            SUM(line_net) AS line_net,SUM(costs) AS costs,SUM(missing_cost) AS missing_cost,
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
            WHERE s.status IN ('CONFIRMED','RETURNED','PARTIALLY_RETURNED') AND {where}
            GROUP BY n.method ORDER BY documents DESC""",
            **params,
        )
