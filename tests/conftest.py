import os
import tempfile

import pytest

from app import create_app
from app.extensions import db
from app.services.seed import seed_demo_accounts
from config import TestingConfig


@pytest.fixture
def app():
    upload_dir = tempfile.mkdtemp(prefix="clubflow_test_uploads_")

    class LocalTestConfig(TestingConfig):
        UPLOAD_FOLDER = upload_dir

    app = create_app(LocalTestConfig)
    with app.app_context():
        db.create_all()
        seed_demo_accounts()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login_as(client, identifier: str, password: str):
    return client.post(
        "/login",
        data={"identifier": identifier, "password": password},
        follow_redirects=True,
    )


def logout(client):
    return client.post("/logout", follow_redirects=True)
