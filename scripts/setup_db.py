#!/usr/bin/env python
"""Database setup — creates schema via Alembic or direct SQLAlchemy.

Usage:
    python scripts/setup_db.py              # SQLite (default)
    DATABASE_URL=postgresql://user:pass@localhost/media_studio python scripts/setup_db.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from media_studio.db import Base, create_db_engine, create_tables


def main():
    db_url = os.environ.get("DATABASE_URL", "sqlite:///media_studio.db")
    print(f"Database: {db_url.split('@')[-1] if '@' in db_url else db_url}")

    engine = create_db_engine(db_url)
    create_tables(engine)

    from sqlalchemy.orm import sessionmaker
    Session = sessionmaker(bind=engine)
    session = Session()

    from media_studio.db import Tenant, Channel
    existing = session.query(Tenant).first()
    if not existing:
        tenant = Tenant(id="pilot-tenant", name="Pilot")
        session.add(tenant)
        session.flush()

        channel = Channel(
            tenant_id="pilot-tenant",
            id="ch-stallion",
            config={"name": "Stallion Channel", "voice_id": "en-US-GuyNeural"},
        )
        session.add(channel)
        session.commit()
        print("Created pilot tenant + stallion channel")
    else:
        print(f"Database already has tenant: {existing.name}")

    count = session.execute(
        __import__("sqlalchemy").text("SELECT count(*) FROM production_runs")
    ).scalar()
    print(f"Production runs: {count}")
    session.close()
    print("Setup complete")


if __name__ == "__main__":
    main()
