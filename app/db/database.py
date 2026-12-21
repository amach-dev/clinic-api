import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import sessionmaker, Session


# Load .env from project root
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


database_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME"),
    query={"charset": "utf8mb4"}
)


engine = create_engine(
    database_url,
    pool_pre_ping=True
)


@event.listens_for(engine, "connect")
def set_mysql_session_timezone(dbapi_connection, _connection_record):
    """Align MySQL date/time functions with the clinic's UTC+01:00 clock."""
    cursor = dbapi_connection.cursor()

    try:
        cursor.execute("SET time_zone = '+01:00'")
    finally:
        cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


def get_db():
    db: Session = SessionLocal()

    try:
        yield db
    finally:
        db.close()