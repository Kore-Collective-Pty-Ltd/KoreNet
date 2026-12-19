import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

<<<<<<< origin/main
=======
from essl_common.config import get_settings
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
from essl_common.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

<<<<<<< origin/main
postgres_password = os.environ.get("POSTGRES_PASSWORD")
if not os.environ.get("DATABASE_URL") and not postgres_password:
    raise RuntimeError(
        "POSTGRES_PASSWORD (or DATABASE_URL) must be set; no default credentials are permitted"
    )
db_url = os.environ.get(
    "DATABASE_URL",
    f"postgresql://{os.environ.get('POSTGRES_USER', 'essl')}:"
    f"{postgres_password}@"
    f"{os.environ.get('POSTGRES_HOST', 'localhost')}:"
    f"{os.environ.get('POSTGRES_PORT', '5432')}/"
    f"{os.environ.get('POSTGRES_DB', 'essl')}",
)
config.set_main_option("sqlalchemy.url", db_url)
=======
# Azure SQL only (PostgreSQL is retired). DATABASE_URL may override with an
# explicit mssql SQLAlchemy URL; otherwise the URL is derived from
# KORENET_SQL_CONNECTION_STRING. Both paths fail closed when unset.
database_url = os.environ.get("DATABASE_URL", "").strip()
if database_url:
    if not database_url.lower().startswith("mssql+"):
        raise RuntimeError(
            "DATABASE_URL must be an Azure SQL (mssql+pyodbc) SQLAlchemy URL; "
            "PostgreSQL is retired"
        )
    db_url = database_url
else:
    # Raises RuntimeError if KORENET_SQL_CONNECTION_STRING is unset:
    # no default credentials are permitted.
    db_url = get_settings().sql_dsn_sync
# ConfigParser interpolation treats '%' specially; the URL-encoded
# odbc_connect query contains '%XX' escapes.
config.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
