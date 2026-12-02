"""Nox-сессии проверок проекта: ruff + basedpyright strict.

Запуск через окружение проекта (uv), изоляция сессий не нужна —

    uv run nox              # все проверки
    uv run nox -s ruff      # только линтер
    uv run nox -s basedpyright
"""

import nox

nox.options.default_venv_backend = "none"
nox.options.sessions = ["ruff", "basedpyright"]
nox.options.error_on_external_run = True


@nox.session
def ruff(session: nox.Session) -> None:
    """Линтинг ruff (правила в pyproject.toml, [tool.ruff])."""
    session.run("ruff", "check", ".")


@nox.session
def basedpyright(session: nox.Session) -> None:
    """Строгая проверка типов (конфиг в pyproject.toml, [tool.basedpyright])."""
    session.run("basedpyright")
