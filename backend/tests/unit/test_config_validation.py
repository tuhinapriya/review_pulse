import pytest

from app.config import (
    config_diagnostics,
    normalized_environment,
    runtime_config_issues,
    settings,
)
from app.main import validate_startup_config_or_raise


def test_runtime_config_rejects_placeholder_prod_secrets(monkeypatch):
    monkeypatch.setattr(settings, "environment", " Production ")
    monkeypatch.setattr(settings, "secret_key", "change-me-in-production")
    monkeypatch.setattr(settings, "admin_token", "change-me-admin-token")
    monkeypatch.setattr(settings, "cors_origins", [])

    issues = runtime_config_issues()

    assert "SECRET_KEY cannot use the development placeholder in production" in issues
    assert "ADMIN_TOKEN cannot use the development placeholder in production" in issues
    assert "CORS_ORIGINS must include at least one origin in production" in issues


def test_runtime_config_requires_positive_embedding_dim(monkeypatch):
    monkeypatch.setattr(settings, "embedding_dim", 0)
    assert "EMBEDDING_DIM must be a positive integer" in runtime_config_issues()


def test_config_diagnostics_exposes_runtime_issues(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "embedding_dim", 0)

    diagnostics = config_diagnostics()
    assert diagnostics["runtime_issues"]
    assert diagnostics["config_valid"] is False


def test_startup_fails_in_production_when_config_invalid(monkeypatch):
    monkeypatch.setattr(settings, "environment", "  PRODUCTION ")
    diagnostics = {"config_valid": False, "supabase_issues": ["x"], "llm_issues": [], "runtime_issues": []}

    with pytest.raises(RuntimeError, match="Invalid production configuration"):
        validate_startup_config_or_raise(diagnostics)


def test_startup_allows_invalid_config_outside_production(monkeypatch):
    monkeypatch.setattr(settings, "environment", "development")
    diagnostics = {"config_valid": False, "supabase_issues": ["x"], "llm_issues": [], "runtime_issues": []}

    validate_startup_config_or_raise(diagnostics)


def test_normalized_environment_strips_and_lowercases(monkeypatch):
    monkeypatch.setattr(settings, "environment", "  ProDuctIon  ")
    assert normalized_environment() == "production"
