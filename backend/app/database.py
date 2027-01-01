import os
from sqlalchemy import inspect, text
from sqlmodel import SQLModel, create_engine, Session

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./learning.db")
engine = create_engine(DATABASE_URL, echo=False, connect_args={"check_same_thread": False})


def init_db():
    # Import models so SQLModel knows about every table before creating them.
    import app.models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    _add_missing_columns()


def _add_missing_columns():
    """Tiny migration helper: create_all() makes new tables but never adds new
    columns to tables that already exist. So for every model column that the
    database doesn't have yet, run ALTER TABLE ... ADD COLUMN.

    Only handles *adding* columns. Renames or type changes need a manual migration.
    """
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            existing = {col["name"] for col in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                col_type = column.type.compile(engine.dialect)
                default = column.default.arg if column.default is not None else None
                sql = f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {col_type}'
                if isinstance(default, (str, int, float)):
                    sql += f" DEFAULT {default!r}"
                conn.execute(text(sql))


def get_session():
    with Session(engine) as session:
        yield session
