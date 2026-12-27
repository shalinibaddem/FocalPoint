from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.app.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
database_url = settings.database_url
if database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg2://", 1)
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    columns = {column["name"] for column in inspect(engine).get_columns("claim_jobs")}
    document_columns = {column["name"] for column in inspect(engine).get_columns("stored_documents")}
    additions = {
        "extraction_json": "JSON",
        "adjudication_json": "JSON",
        "officer_action_json": "JSON",
        "soap_submission_json": "JSON",
        "progress_stage": "VARCHAR(64) NOT NULL DEFAULT 'queued'",
        "progress_percent": "INTEGER NOT NULL DEFAULT 0",
        "progress_message": "TEXT",
        "network": "BOOLEAN",
    }
    with engine.begin() as connection:
        for name, sql_type in additions.items():
            if name not in columns:
                connection.exec_driver_sql(f"ALTER TABLE claim_jobs ADD COLUMN {name} {sql_type}")
        if "visual_hash" not in document_columns:
            connection.exec_driver_sql("ALTER TABLE stored_documents ADD COLUMN visual_hash VARCHAR(16)")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
