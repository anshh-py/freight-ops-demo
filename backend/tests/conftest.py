import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.middleware import _login_limiter, _webhook_limiter
from app.core.security import hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User

TEST_DATABASE_URL = "sqlite:///./test_fleetparts.db"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    # Reset in-process rate limiter windows so automated tests are not throttled.
    _login_limiter._hits.clear()
    _webhook_limiter._hits.clear()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.pop(get_db, None)
    _login_limiter._hits.clear()
    _webhook_limiter._hits.clear()


@pytest.fixture()
def demo_user(db):
    user = User(
        username="admin",
        full_name="FleetParts Admin",
        email="admin@fleetparts.demo",
        hashed_password=hash_password("demo123"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def auth_headers(client, demo_user):
    res = client.post("/auth/login", json={"username": "admin", "password": "demo123"})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
