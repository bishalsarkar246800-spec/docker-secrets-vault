import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set test environment variables BEFORE importing app modules
os.environ["ENV"] = "test"
os.environ["VAULT_MASTER_KEY"] = "UiLd6FhasT0cqavwHFNrnL0OTUgdgrkIZuYcr55lcvA="
os.environ["JWT_SECRET_KEY"] = "testjwtsecretkeywith32characterslong12345"
os.environ["DATABASE_URL"] = "sqlite:///./test_vault.db"
os.environ["INITIAL_ADMIN_USER"] = "admin"
os.environ["INITIAL_ADMIN_PASSWORD"] = "Admin123456!"

from app.database import Base, get_db
from app.main import app, seed_initial_admin
from app.models import User, UserRole
from app.auth import hash_password, create_access_token

# Test database setup with SQLite
TEST_DB_URL = "sqlite:///./test_vault.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    seed_initial_admin(db)
    db.close()
    yield
    Base.metadata.drop_all(bind=test_engine)
    if os.path.exists("./test_vault.db"):
        os.remove("./test_vault.db")


@pytest.fixture
def db_session():
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_token(db_session):
    user = db_session.query(User).filter(User.username == "admin").first()
    if not user:
        user = User(
            username="admin",
            password_hash=hash_password("Admin123456!"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()
    return create_access_token({"sub": user.username, "role": user.role.value, "uid": user.id})


@pytest.fixture
def developer_token(db_session):
    user = db_session.query(User).filter(User.username == "dev_user").first()
    if not user:
        user = User(
            username="dev_user",
            password_hash=hash_password("DevPassword123!"),
            role=UserRole.DEVELOPER,
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()
    return create_access_token({"sub": user.username, "role": user.role.value, "uid": user.id})


@pytest.fixture
def readonly_token(db_session):
    user = db_session.query(User).filter(User.username == "readonly_user").first()
    if not user:
        user = User(
            username="readonly_user",
            password_hash=hash_password("ReadOnly123!"),
            role=UserRole.READONLY,
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()
    return create_access_token({"sub": user.username, "role": user.role.value, "uid": user.id})
