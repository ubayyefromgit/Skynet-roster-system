import time
import os
import psycopg2
from psycopg2 import OperationalError

def wait_for_postgres():
    """
    Waits for the postgres database to become available.
    """
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("DATABASE_URL not set. Skipping wait.")
        return

    # Parse simplified connection params if possible, or try connecting
    # Note: asyncpg url (postgresql+asyncpg) might confuse psycopg2 if used directly
    # Docker-compose usually sets a clean connection string or we need to parse it.
    # For reliability in this script, we assume standard DSN or we strictly parse.
    # However, for simplicity here, we'll try to connect using the standard env vars 
    # if defined (PGHOST, etc) or parse the URL if it's a standard string.
    
    # Quick hack: If DATABASE_URL starts with postgresql+asyncpg, replace with postgresql
    # so psycopg2 can understand it for the check.
    dsn = db_url.replace("postgresql+asyncpg://", "postgresql://")
    
    print(f"Waiting for database at {dsn.split('@')[-1]}...") # Don't log credentials

    while True:
        try:
            conn = psycopg2.connect(dsn)
            conn.close()
            print("Database is ready!")
            break
        except OperationalError as e:
            print(f"Database not ready yet, waiting... ({e})")
            time.sleep(2)

if __name__ == "__main__":
    wait_for_postgres()
