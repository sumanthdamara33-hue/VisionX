import os
import tempfile

import pytest

from app import create_app


@pytest.fixture
def app():
    handle, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(handle)
    test_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-key-not-for-production",
        "DATABASE_PATH": path,
        "WTF_CSRF_ENABLED": False,
        "PAYMENT_MODE": "demo",
    })
    yield test_app
    os.unlink(path)


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, email="customer@example.com"):
    return client.post("/api/register", json={
        "name": "Test Customer",
        "email": email,
        "password": "test-password-123",
    })


@pytest.fixture
def register_user():
    return register
