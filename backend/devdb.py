"""Local development Postgres (no sudo, no Docker). Production on EC2 uses a normal Postgres install.

    uv run python devdb.py      # starts it, prints RB_DATABASE_URL, keeps running
"""
import time
from pathlib import Path

import pgserver

DATA = Path(__file__).resolve().parent / ".pgdata"

srv = pgserver.get_server(DATA, cleanup_mode=None)
srv.psql("CREATE DATABASE rivalbrief;") if "rivalbrief" not in srv.psql("\\l") else None
print(f"RB_DATABASE_URL={srv.get_uri('rivalbrief')}", flush=True)
while True:
    time.sleep(3600)
