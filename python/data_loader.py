"""
MediFlow — Data Loader
Executes schema.sql then seed.sql against the configured PostgreSQL database.

Usage:
    python python/data_loader.py            # Load schema + seed data
    python python/data_loader.py --reset    # Drop & recreate DB first, then load
"""

import argparse
import logging
import os
import sys
import time
from datetime import datetime

import psycopg2

# ---------------------------------------------------------------------------
# Path setup — allow imports from project root
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import config.config as cfg
from python.db.connection import get_connection, get_admin_connection

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
log_dir = os.path.join(os.path.dirname(__file__), '..', 'logs')
os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL, logging.INFO),
    format='%(asctime)s  %(levelname)-8s  %(name)s — %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            os.path.join(log_dir, f"data_loader_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
        ),
    ]
)
logger = logging.getLogger('mediflow.data_loader')

# ---------------------------------------------------------------------------
# SQL file paths
# ---------------------------------------------------------------------------
SQL_DIR = os.path.join(os.path.dirname(__file__), '..', 'sql')
SCHEMA_FILE = os.path.join(SQL_DIR, 'schema.sql')
SEED_FILE = os.path.join(SQL_DIR, 'seed.sql')


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------

def read_sql_file(path: str) -> str:
    """Read and return the content of a SQL file."""
    logger.debug("Reading SQL file: %s", path)
    if not os.path.exists(path):
        raise FileNotFoundError(f"SQL file not found: {path}")
    with open(path, 'r', encoding='utf-8') as fh:
        return fh.read()


def execute_sql_file(conn, filepath: str, label: str) -> bool:
    """
    Execute a SQL file using psycopg2.
    Returns True on success, False on failure.
    Rolls back the transaction on any error.
    """
    logger.info("► Starting: %s  [%s]", label, os.path.basename(filepath))
    start_time = time.perf_counter()

    try:
        sql = read_sql_file(filepath)
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        elapsed = time.perf_counter() - start_time
        logger.info("✔ Completed: %s  (%.2f s)", label, elapsed)
        return True

    except psycopg2.Error as exc:
        conn.rollback()
        logger.error("✘ Failed: %s", label)
        logger.error("  PostgreSQL error: %s", exc.pgerror or str(exc))
        logger.error("  SQLSTATE: %s", exc.pgcode)
        return False

    except FileNotFoundError as exc:
        logger.error("✘ Failed: %s — %s", label, exc)
        return False

    except Exception as exc:
        conn.rollback()
        logger.error("✘ Unexpected error in %s: %s", label, exc)
        return False


def reset_database() -> bool:
    """
    Drop the mediflow database and recreate it from scratch.
    Connects to the 'postgres' maintenance database to perform this.
    Returns True on success.
    """
    db_name = cfg.DB_NAME
    logger.warning("⚠ RESET MODE: Dropping database '%s' ...", db_name)

    admin_conn = None
    try:
        admin_conn = get_admin_connection(dbname='postgres')

        with admin_conn.cursor() as cur:
            # Terminate all existing connections to the target database
            cur.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (db_name,)
            )
            terminated = cur.rowcount
            if terminated > 0:
                logger.info("Terminated %d existing connection(s) to '%s'.", terminated, db_name)

            # Drop the database if it exists
            cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
            logger.info("Database '%s' dropped.", db_name)

            # Recreate the database
            cur.execute(f'CREATE DATABASE "{db_name}" ENCODING = \'UTF8\'')
            logger.info("Database '%s' recreated.", db_name)

        return True

    except psycopg2.Error as exc:
        logger.error("Database reset failed: %s", exc.pgerror or str(exc))
        return False

    finally:
        if admin_conn:
            admin_conn.close()


def load_data(reset: bool = False) -> dict:
    """
    Main loading pipeline:
      1. (Optional) Reset the database.
      2. Execute schema.sql.
      3. Execute seed.sql.

    Returns a summary dict with step results.
    """
    cfg.validate()

    summary = {
        'reset':  None,
        'schema': False,
        'seed':   False,
        'errors': [],
    }

    logger.info("=" * 60)
    logger.info("MediFlow Data Loader — %s", datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("Target:  %s@%s:%s/%s", cfg.DB_USER, cfg.DB_HOST, cfg.DB_PORT, cfg.DB_NAME)
    logger.info("ENV:     %s", cfg.APP_ENV)
    logger.info("=" * 60)

    # Step 1: Optional reset
    if reset:
        success = reset_database()
        summary['reset'] = success
        if not success:
            summary['errors'].append('Database reset failed — aborting.')
            return summary

    # Step 2: Connect and run SQL files
    conn = None
    try:
        logger.info("Connecting to PostgreSQL ...")
        conn = get_connection()
        # Disable autocommit so we control transactions per file
        conn.autocommit = False
        logger.info("Connection established.")

        # Step 3: Execute schema.sql
        schema_ok = execute_sql_file(conn, SCHEMA_FILE, 'Schema creation (schema.sql)')
        summary['schema'] = schema_ok
        if not schema_ok:
            summary['errors'].append('schema.sql failed — seed skipped.')
        else:
            # Step 4: Execute seed.sql
            seed_ok = execute_sql_file(conn, SEED_FILE, 'Seed data insertion (seed.sql)')
            summary['seed'] = seed_ok
            if not seed_ok:
                summary['errors'].append('seed.sql failed.')

    except Exception as exc:
        logger.error("Unhandled error during data load: %s", exc)
        summary['errors'].append(str(exc))

    finally:
        if conn:
            conn.close()
            logger.debug("psycopg2 connection closed.")

    return summary


def print_summary(summary: dict) -> None:
    """Print a formatted success/failure summary to stdout."""
    logger.info("")
    logger.info("=" * 60)
    logger.info("LOAD SUMMARY")
    logger.info("=" * 60)

    statuses = {
        True:  '✔ SUCCESS',
        False: '✘ FAILED ',
        None:  '— SKIPPED',
    }

    if summary['reset'] is not None:
        logger.info("  Database Reset : %s", statuses[summary['reset']])

    logger.info("  Schema (DDL)   : %s", statuses[summary['schema']])
    logger.info("  Seed Data      : %s", statuses[summary['seed']])

    if summary['errors']:
        logger.info("")
        logger.warning("Errors encountered:")
        for err in summary['errors']:
            logger.warning("  • %s", err)

    all_ok = summary['schema'] and summary['seed']
    if all_ok:
        logger.info("")
        logger.info("✔ MediFlow database is ready.")
        logger.info("  Run the dashboard:  streamlit run python/dashboard.py")
        logger.info("  Run the API:        uvicorn python.api:app --reload")
    else:
        logger.error("")
        logger.error("✘ Data loading completed with errors. Check the log above.")

    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description='MediFlow Data Loader — populate PostgreSQL with schema and seed data.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python python/data_loader.py
  python python/data_loader.py --reset
        """
    )
    parser.add_argument(
        '--reset',
        action='store_true',
        help='Drop and recreate the database before loading (destructive).'
    )
    return parser.parse_args()


if __name__ == '__main__':
    args = parse_args()

    if args.reset:
        print("\n⚠  WARNING: --reset will DROP and recreate the database.")
        confirm = input("   Type 'yes' to proceed: ").strip().lower()
        if confirm != 'yes':
            print("Aborted.")
            sys.exit(0)

    result = load_data(reset=args.reset)
    print_summary(result)

    # Exit code: 0 = success, 1 = partial failure
    sys.exit(0 if (result['schema'] and result['seed']) else 1)
