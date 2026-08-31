import os
# Force test DB before app imports
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pathlib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base
from app.db.session import get_db
from app.main import app

# Use file test.db for scheduler job store compatibility (memory loses tables)
TEST_DB_URL = "sqlite:///./test.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def setup_db():
    # Clean slate per test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # WAL + FK
    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
        conn.exec_driver_sql("PRAGMA foreign_keys=ON;")
    yield
    Base.metadata.drop_all(bind=engine)
    # Remove file if exists (keep for scheduler? but we drop)
    try:
        pathlib.Path("test.db").unlink(missing_ok=True)
        pathlib.Path("test.db-journal").unlink(missing_ok=True)
        pathlib.Path("test.db-wal").unlink(missing_ok=True)
        pathlib.Path("test.db-shm").unlink(missing_ok=True)
    except Exception:
        pass

@pytest.fixture
def client(setup_db):
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
