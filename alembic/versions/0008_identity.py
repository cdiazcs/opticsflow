from alembic import op
import sqlalchemy as sa
from src.opticsflow.infrastructure.database.identity_schema import CHILDREN,registry,backfill,release

revision="0008"
down_revision="0007"


def indexes(key,opening):
    op.drop_index("one_opening",table_name="stock_lines")
    op.create_index("one_opening","stock_lines",[opening],unique=True,postgresql_where=sa.text("quantity IS NOT NULL"))
    op.drop_index("uq_initial",table_name="movimientos")
    op.create_index("uq_initial","movimientos",[key],unique=True,postgresql_where=sa.text("kind='INITIAL_STOCK'"))
    op.drop_index("ix_mov_code_id",table_name="movimientos")
    op.create_index("ix_mov_code_id","movimientos",[key,"id"])
    op.drop_constraint("uq_mov_request","movimientos")
    op.create_unique_constraint("uq_mov_request","movimientos",[key,"request_key"])


def upgrade():
    conn=op.get_bind()
    registry(sa.MetaData()).create(conn)
    def query(sql,**params):
        result=conn.execute(sa.text(sql),params)
        return result.mappings().all() if result.returns_rows else []
    for table in ("productos",*CHILDREN):
        op.add_column(table,sa.Column("product_id",sa.String(36)))
    backfill(query)
    for table in ("productos",*CHILDREN):
        op.alter_column(table,"product_id",nullable=False)
        op.create_foreign_key(None,table,"product_identities",["product_id"],["product_id"])
        for fk in sa.inspect(conn).get_foreign_keys(table):
            if fk["referred_table"]=="productos":
                op.drop_constraint(fk["name"],table)
    op.create_unique_constraint("uq_live_identity","productos",["product_id"])
    indexes("product_id","product_id")
    release(query)
    op.execute("""CREATE FUNCTION immutable_product_id() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.product_id IS DISTINCT FROM OLD.product_id THEN
            RAISE EXCEPTION 'Identidad inmutable';
          END IF;
          RETURN NEW;
        END $$""")
    for table in ("product_identities","productos",*CHILDREN):
        op.execute(f"""CREATE TRIGGER immutable_{table} BEFORE UPDATE OF product_id ON {table}
                    FOR EACH ROW EXECUTE FUNCTION immutable_product_id()""")


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM product_identities WHERE retired IS NOT NULL")):
        raise ValueError("Recupera el respaldo previo para conservar identidades retiradas")
    for table in ("product_identities","productos",*CHILDREN):
        op.execute(f"DROP TRIGGER immutable_{table} ON {table}")
    op.execute("DROP FUNCTION immutable_product_id()")
    indexes("codigo","code")
    for table in CHILDREN:
        op.create_foreign_key(None,table,"productos",["codigo" if table=="movimientos" else "code"],["codigo"])
    for table in (*CHILDREN,"productos"):
        op.drop_column(table,"product_id")
    op.drop_table("product_identities")
