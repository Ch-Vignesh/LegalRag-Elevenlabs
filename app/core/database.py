from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings


settings = get_settings()

connect_args = (
    {"check_same_thread": False, "timeout": 30}
    if settings.database_url.startswith("sqlite")
    else {}
)
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
        finally:
            cursor.close()


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from app.models import document, user  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_users_phone_number_nullable()


def _migrate_sqlite_users_phone_number_nullable() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    with engine.begin() as connection:
        inspector = inspect(connection)
        if "users" not in inspector.get_table_names():
            return

        columns = {column["name"]: column for column in inspector.get_columns("users")}
        phone_column = columns.get("phone_number")
        if phone_column is None or phone_column.get("nullable", False):
            return

        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql("DROP TABLE IF EXISTS users__new")
        connection.exec_driver_sql(
            """
            CREATE TABLE users__new (
                id VARCHAR(36) NOT NULL PRIMARY KEY,
                username VARCHAR(80) NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                phone_number VARCHAR(32)
            )
            """
        )
        connection.exec_driver_sql(
            """
            INSERT INTO users__new (id, username, password_hash, phone_number)
            SELECT id, username, password_hash, phone_number
            FROM users
            """
        )
        connection.exec_driver_sql("DROP TABLE users")
        connection.exec_driver_sql("ALTER TABLE users__new RENAME TO users")
        connection.exec_driver_sql("CREATE UNIQUE INDEX ix_users_username ON users (username)")
        connection.exec_driver_sql("CREATE UNIQUE INDEX ix_users_phone_number ON users (phone_number)")
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
