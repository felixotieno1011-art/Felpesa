"""APP_ENV=prod refuses unsafe settings."""
import pytest
from pydantic import ValidationError

from app.core.config import Settings

OK = dict(_env_file=None, app_env="prod", postgres_user="u", postgres_db="d",
          postgres_password="a-long-random-db-password", jwt_secret="Zq8vK2mXp4Rt7LnB1wYc9HdJ5sFgA3eU6oPi0QxV",
          require_pin=True, withdrawal_mode="provider", payment_provider="daraja",
          pin_pepper="Hq7Lm2Zx9Vb4Nc8Rt1Yp6Ws3Kd5Fg0JvB2nM8")


def test_safe_prod_config_loads():
    assert Settings(**OK).app_env == "prod"


@pytest.mark.parametrize("bad", [
    {"postgres_password": "felpesa_dev"},
    {"require_pin": False},
    {"withdrawal_mode": "simulated"},
    {"payment_provider": "mock"},
    {"jwt_secret": "x" * 40},
    {"pin_pepper": "dev-pin-pepper-change-me-in-prod-env"},
    {"pin_pepper": "short"},
    {"jwt_secret": "change-me-please-change-me-please-xx"},
])
def test_unsafe_prod_config_is_refused(bad):
    with pytest.raises(ValidationError):
        Settings(**{**OK, **bad})
