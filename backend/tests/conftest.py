import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    app = create_app(dict(TESTING=True, SECRET_KEY="test-only-key", DEMO_MODE=True,
                          SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'test.db'}"))
    app.instance_path = str(tmp_path)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def mutation():
    return {"X-SafeStride-Request": "1"}

