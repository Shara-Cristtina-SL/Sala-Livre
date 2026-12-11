import pytest

from scripts import seed


def test_main_blocks_execution_outside_development(monkeypatch):
    monkeypatch.setattr(seed.settings, "app_env", "production")

    session_local_mock = lambda: pytest.fail(
        "SessionLocal não deveria ser chamado."
    )
    monkeypatch.setattr(seed, "SessionLocal", session_local_mock)

    with pytest.raises(
        RuntimeError,
        match="O seed só pode ser executado em ambiente de desenvolvimento.",
    ):
        seed.main()
