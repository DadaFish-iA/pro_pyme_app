from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./pro_pyme.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def run_light_migrations():
    """create_all() no agrega columnas a tablas ya existentes.

    Sin esto, una base de datos en uso reventaría al añadir campos nuevos
    (bonos, horas extras, retención...). Aplicamos solo ALTER TABLE ADD COLUMN,
    que en SQLite es seguro e idempotente.
    """
    migrations = [
        # columnas de la primera migración
        ("payrolls", "base_salary", "FLOAT DEFAULT 0"),
        ("payrolls", "bonuses", "FLOAT DEFAULT 0"),
        ("payrolls", "overtime", "FLOAT DEFAULT 0"),
        ("payrolls", "afp_rate", "FLOAT DEFAULT 0"),
        ("payrolls", "retention_amount", "FLOAT DEFAULT 0"),
        # aportes del empleador y datos para el archivo de Previred
        ("payrolls", "days_worked", "INTEGER DEFAULT 30"),
        ("payrolls", "taxable_income", "FLOAT DEFAULT 0"),
        ("payrolls", "sis_amount", "FLOAT DEFAULT 0"),
        ("payrolls", "cesantia_employer_amount", "FLOAT DEFAULT 0"),
        ("payrolls", "mutual_amount", "FLOAT DEFAULT 0"),
        ("payrolls", "employer_cost", "FLOAT DEFAULT 0"),
        ("payrolls", "uf_value", "FLOAT DEFAULT 0"),
        ("employees", "mother_last_name", "VARCHAR DEFAULT ''"),
        ("employees", "sex", "VARCHAR DEFAULT ''"),
        ("employees", "nationality", "VARCHAR DEFAULT '0'"),
        ("employees", "pension_regime", "VARCHAR DEFAULT 'AFP'"),
        ("employees", "family_allowance_tranche", "VARCHAR DEFAULT 'D'"),
        ("employees", "health_institution", "VARCHAR DEFAULT '07'"),
        ("employees", "health_plan_currency", "VARCHAR DEFAULT '1'"),
        ("employees", "health_contract_number", "VARCHAR DEFAULT ''"),
        ("employees", "cesantia_mode", "VARCHAR DEFAULT 'obligatorio'"),
        ("payrolls", "cesantia_mode", "VARCHAR DEFAULT 'obligatorio'"),
        ("company", "mutual_code", "VARCHAR DEFAULT '00'"),
        ("company", "mutual_rate", "FLOAT DEFAULT 0"),
        ("company", "ccaf_code", "VARCHAR DEFAULT '00'"),
        ("company", "uf_value", "FLOAT DEFAULT 39000"),
        ("company", "logo_path", "VARCHAR DEFAULT ''"),
    ]
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl in migrations:
            if not inspector.has_table(table):
                continue
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
