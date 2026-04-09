"""
MediFlow — Database Connection Module
Provides SQLAlchemy engine (with pooling) and raw psycopg2 connection.
"""

import logging
import sys
import os

import psycopg2
import psycopg2.extras
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool

# Resolve project root so config can be imported from anywhere
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
import config.config as cfg

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level singletons — created lazily
# ---------------------------------------------------------------------------
_engine = None
_SessionLocal = None


def get_engine():
    """
    Return (or lazily create) a SQLAlchemy engine with connection pooling.

    Pool parameters:
        pool_size=5      — keep 5 connections open at all times
        max_overflow=10  — allow up to 10 extra connections under load
        pool_timeout=30  — raise after 30 s if no connection available
        pool_recycle=1800 — recycle connections every 30 minutes to avoid
                           stale connection issues with PostgreSQL's idle
                           connection timeout
    """
    global _engine
    if _engine is None:
        cfg.validate()
        logger.info(
            "Creating SQLAlchemy engine: %s@%s:%s/%s",
            cfg.DB_USER, cfg.DB_HOST, cfg.DB_PORT, cfg.DB_NAME
        )
        try:
            _engine = create_engine(
                cfg.DATABASE_URL,
                poolclass=QueuePool,
                pool_size=5,
                max_overflow=10,
                pool_timeout=30,
                pool_recycle=1800,
                pool_pre_ping=True,   # verify connection health before use
                echo=(cfg.APP_ENV == 'development'),
            )
            logger.info("SQLAlchemy engine created successfully.")
        except Exception as exc:
            logger.error("Failed to create SQLAlchemy engine: %s", exc)
            raise
    return _engine


def get_session_factory():
    """Return the SQLAlchemy SessionLocal factory (created lazily)."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine()
        )
    return _SessionLocal


def get_db_session():
    """
    FastAPI-compatible dependency generator.
    Yields a database session and ensures it is closed after use.

    Usage in FastAPI:
        @app.get("/something")
        def endpoint(db: Session = Depends(get_db_session)):
            ...
    """
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_connection():
    """
    Return a raw psycopg2 connection using the DSN from config.
    Suitable for executing raw .sql files via cursor.execute().

    Caller is responsible for closing the connection.
    """
    cfg.validate()
    logger.debug("Opening raw psycopg2 connection to %s/%s", cfg.DB_HOST, cfg.DB_NAME)
    try:
        conn = psycopg2.connect(
            host=cfg.DB_HOST,
            port=cfg.DB_PORT,
            dbname=cfg.DB_NAME,
            user=cfg.DB_USER,
            password=cfg.DB_PASSWORD,
            connect_timeout=10,
            cursor_factory=psycopg2.extras.RealDictCursor,
        )
        logger.debug("psycopg2 connection established.")
        return conn
    except psycopg2.OperationalError as exc:
        logger.error("psycopg2 connection failed: %s", exc)
        raise


def get_admin_connection(dbname: str = 'postgres'):
    """
    Return a raw psycopg2 connection to the admin/maintenance database.
    Used by data_loader.py for DROP/CREATE DATABASE operations.
    """
    cfg.validate()
    conn = psycopg2.connect(
        host=cfg.DB_HOST,
        port=cfg.DB_PORT,
        dbname=dbname,
        user=cfg.DB_USER,
        password=cfg.DB_PASSWORD,
        connect_timeout=10,
    )
    conn.autocommit = True
    return conn


def test_connection() -> bool:
    """
    Verify database connectivity using SQLAlchemy.
    Returns True on success, False on failure.
    Logs the result at appropriate levels.
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.scalar()
            logger.info("Database connection OK. PostgreSQL version: %s", version)
        return True
    except Exception as exc:
        logger.error("Database connection test FAILED: %s", exc)
        return False
