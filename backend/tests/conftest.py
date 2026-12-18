from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.api.database import get_db
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.persistence import models  # noqa: F401 - enregistre les modeles ORM


@pytest.fixture(autouse=True)
def isolate_api_database(tmp_path):
    """Utilise SQLite temporaire pour les routes sans dépendre d'une DB locale."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'api-tests.db').as_posix()}")
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with test_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


@pytest.fixture
def api_client() -> TestClient:
    return TestClient(app)
