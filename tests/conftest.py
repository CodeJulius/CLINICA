import pytest

from src import db


@pytest.fixture(autouse=True)
def entorno_temporal(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    for var in ("SMTP_USER", "SMTP_PASSWORD", "API_URL", "API_USER", "CLINICA_EMAIL", "ADMIN_PASSWORD"):
        monkeypatch.delenv(var, raising=False)
    db.init_db()
