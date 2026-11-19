import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def generated_env(tmp_path):
    output = tmp_path / "server.env"
    command = [
        sys.executable,
        str(ROOT / "deploy/init_env.py"),
        "--site-url",
        "http://192.168.1.50:3000",
        "--output",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0
    values = dict(
        line.split("=", 1)
        for line in output.read_text().splitlines()
        if line and not line.startswith("#")
    )
    for key in ("POSTGRES_PASSWORD", "POSTGRES_ADMIN_PASSWORD", "ADMIN_PASSWORD", "SECRET_KEY"):
        assert values[key] not in result.stdout
        assert len(values[key]) >= 32
    assert len({values[key] for key in ("POSTGRES_PASSWORD", "POSTGRES_ADMIN_PASSWORD", "SECRET_KEY")}) == 3
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    original = output.read_bytes()
    repeated = subprocess.run(command, capture_output=True, text=True)
    assert repeated.returncode != 0
    assert output.read_bytes() == original
    return output


def test_server_credentials_are_private_unique_and_never_overwritten(tmp_path):
    generated_env(tmp_path)


@pytest.mark.parametrize(
    "site_url",
    ["http://example.test:$PORT", "http://example.test:99999", "http://user:pass@example.test"],
)
def test_invalid_or_interpolated_site_url_is_rejected(tmp_path, site_url):
    output = tmp_path / "invalid.env"
    result = subprocess.run(
        [
            sys.executable, str(ROOT / "deploy/init_env.py"),
            "--site-url", site_url, "--output", str(output),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert not output.exists()


def test_compose_does_not_publish_database_or_backend(tmp_path):
    if not shutil.which("docker"):
        pytest.skip("Docker CLI unavailable")
    env_file = generated_env(tmp_path)
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in {
            "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_ADMIN_PASSWORD",
            "SECRET_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD", "SITE_URL",
            "FRONTEND_BIND", "FRONTEND_PORT",
        }
    }
    result = subprocess.run(
        [
            "docker", "compose", "--env-file", str(env_file),
            "-f", str(ROOT / "compose.postgres.yml"), "config", "--format", "json",
        ],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, "Docker Compose configuration is invalid"
    config = json.loads(result.stdout)
    services = config["services"]
    assert "ports" not in services["db"]
    assert "ports" not in services["backend"]
    assert services["frontend"]["ports"][0]["published"] == "3000"
    assert services["backend"]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert config["networks"]["database"]["internal"]
    assert services["db"]["environment"]["POSTGRES_USER"] == "postgres"
    assert services["backend"]["environment"]["POSTGRES_USER"] == "balance_app"
