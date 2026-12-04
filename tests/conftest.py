import pytest
from sqlalchemy.orm import close_all_sessions
from app.main import app
from app.database import Base, engine, get_db, SessionLocal
from app.rate_limit import limiter


@pytest.fixture(autouse=True)
def isolated_request_dependencies(monkeypatch):
    """Give every test a clean database and undo global router overrides."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()

    def test_db():
        with SessionLocal() as db:
            yield db

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = test_db
    monkeypatch.setattr("app.worker.SessionLocal", SessionLocal)
    yield
    close_all_sessions()
    engine.dispose()
    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous)
