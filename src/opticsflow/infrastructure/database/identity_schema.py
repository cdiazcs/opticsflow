"""Esquema de identidades 0008. Las fichas vigentes mantienen sus índices únicos."""
import json
import re
from uuid import uuid4

import sqlalchemy as sa

CHILDREN = ("movimientos","sale_items","sale_return_items","purchase_allocations","stock_lines","physical_counts","reference_costs","removed_products")
FIELDS = "codigo categoria marca modelo color talla precio copias".split()


def registry(meta):
    table=sa.Table("product_identities",meta,
        sa.Column("product_id",sa.String(36),primary_key=True),
        sa.Column("codigo",sa.String(8),nullable=False),
        sa.Column("snapshot",sa.Text,nullable=False),
        sa.Column("started",sa.Text),
        sa.Column("retired",sa.Text))
    sa.Index("ix_identity_code",table.c.codigo)
    return table


def snapshot(row):
    return json.dumps({key:str(row[key]) for key in FIELDS},ensure_ascii=False)


def configure(meta):
    registry(meta)
    for name in CHILDREN:
        table=meta.tables[name]
        for fk in list(table.foreign_keys):
            if fk.target_fullname=="productos.codigo":
                table.constraints.remove(fk.constraint)
                table.foreign_keys.remove(fk)
                fk.parent.foreign_keys.remove(fk)
        if name=="movimientos":continue
        table.append_column(sa.Column("product_id",sa.String(36),sa.ForeignKey("product_identities.product_id"),nullable=False))
    lines=meta.tables["stock_lines"]
    lines.indexes.difference_update([i for i in lines.indexes if i.name=="one_opening"])
    sa.Index("one_opening",lines.c.product_id,unique=True,postgresql_where=sa.text("quantity IS NOT NULL"))


def backfill(query):
    rows=query("SELECT * FROM productos")
    for row in rows:
        pid=str(uuid4())
        query("INSERT INTO product_identities(product_id,codigo,snapshot) VALUES(:pid,:code,:data)",
              pid=pid,code=row["codigo"],data=snapshot(row))
    for name in ("productos",*CHILDREN):
        key="codigo" if name in ("productos","movimientos") else "code"
        query(f"UPDATE {name} SET product_id=(SELECT product_id FROM product_identities i WHERE i.codigo={name}.{key})")
        if query(f"SELECT 1 FROM {name} WHERE product_id IS NULL LIMIT 1"):
            raise ValueError(f"Referencia huérfana en {name}")
    bindings={r["codigo"]:r["product_id"] for r in query("SELECT codigo,product_id FROM productos")}
    for record in query("SELECT id,document FROM purchases WHERE status IN ('DRAFT','PENDING_REVIEW')"):
        doc=json.loads(record["document"])
        doc["_identities"]={a["code"]:bindings.get(a["code"]) for item in doc["items"] for a in item["allocations"]}
        query("UPDATE purchases SET document=:doc WHERE id=:uid",doc=json.dumps(doc,ensure_ascii=False),uid=record["id"])
    if query("""SELECT 1 FROM (SELECT balance,quantity,kind,
        lag(balance,1,0) OVER(PARTITION BY product_id ORDER BY id) AS prior FROM movimientos) m
        WHERE balance<>prior+CASE WHEN kind IN ('SALE','RETURN_OUT','ADJUSTMENT_OUT') THEN -quantity ELSE quantity END LIMIT 1"""):
        raise ValueError("Saldo incompatible con el Kardex")
    if query("""SELECT 1 FROM removed_products r JOIN productos p ON p.codigo=r.code
        WHERE p.active OR COALESCE((SELECT balance FROM movimientos m WHERE m.product_id=r.product_id ORDER BY id DESC LIMIT 1),0)<>0"""):
        raise ValueError("Bajas inconsistentes. Ejecuta review_retired antes de migrar.")


def release(query):
    if query("""SELECT 1 FROM removed_products d LEFT JOIN removal_receipts r ON d.receipt=r.id
                WHERE r.id IS NULL LIMIT 1"""):
        raise ValueError("Baja sin comprobante")
    query("""UPDATE product_identities SET retired=(SELECT h.created FROM removed_products d
        JOIN removal_receipts h ON h.id=d.receipt WHERE d.product_id=product_identities.product_id)
        WHERE product_id IN (SELECT product_id FROM removed_products)""")
    query("DELETE FROM reference_costs WHERE product_id IN (SELECT product_id FROM removed_products)")
    query("DELETE FROM removed_products")
    query("DELETE FROM productos WHERE product_id IN (SELECT product_id FROM product_identities WHERE retired IS NOT NULL)")


def migrate_sqlite(db):
    from sqlalchemy.dialects.sqlite import dialect
    from sqlalchemy.schema import CreateTable, CreateIndex
    def query(sql,**args):
        return db.execute(sql,args).fetchall()
    with db:
        db.execute("BEGIN IMMEDIATE")
        if query("SELECT 1 FROM sqlite_master WHERE name='product_identities'"):
            return
        table=registry(sa.MetaData())
        db.execute(str(CreateTable(table).compile(dialect=dialect())))
        for idx in table.indexes:
            db.execute(str(CreateIndex(idx).compile(dialect=dialect())))
        for name in ("productos",*CHILDREN):
            db.execute(f"ALTER TABLE {name} ADD COLUMN product_id TEXT")
        backfill(query)
        for name in ("productos",*CHILDREN):
            ddl=query("SELECT sql FROM sqlite_master WHERE name=:name",name=name)[0][0]
            indexes=query("SELECT name,sql FROM sqlite_master WHERE tbl_name=:name AND type='index' AND sql IS NOT NULL",name=name)
            ddl=re.sub(r'FOREIGN KEY\(code\) REFERENCES productos \(codigo\),?', '',ddl)
            ddl=ddl.replace(" REFERENCES productos(codigo)","")
            ddl=re.sub(r',\s*\)$',')',ddl)
            unique=" UNIQUE" if name=="productos" else ""
            ddl=ddl.replace("product_id TEXT",f"product_id TEXT NOT NULL{unique} REFERENCES product_identities(product_id)")
            ddl=ddl.replace("UNIQUE(codigo,request_key)","UNIQUE(product_id,request_key)")
            db.execute(ddl.replace(name,"next_"+name,1))
            db.execute(f"INSERT INTO next_{name} SELECT * FROM {name} ORDER BY rowid")
            db.execute(f"DROP TABLE {name}")
            db.execute(f"ALTER TABLE next_{name} RENAME TO {name}")
            for index,sql in indexes:
                if index in ("uq_initial","ix_mov_code_id","one_opening"):
                    sql=re.sub(r'\b(codigo|code)\b','product_id',sql)
                db.execute(sql)
        release(query)
        for name in ("product_identities","productos",*CHILDREN):
            db.execute(f"""CREATE TRIGGER immutable_{name} BEFORE UPDATE OF product_id ON {name}
                WHEN NEW.product_id IS NOT OLD.product_id
                BEGIN SELECT RAISE(ABORT,'Identidad inmutable'); END""")
        if query("PRAGMA foreign_key_check"):
            raise ValueError("Referencias inconsistentes tras migrar")
