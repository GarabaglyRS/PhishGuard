from __future__ import annotations

from app.main import app


def test_intake_router_is_registered() -> None:
    """
    Проверяет, что endpoint Intake API
    действительно зарегистрирован
    в основном FastAPI-приложении.

    Используется публичный механизм
    маршрутизации FastAPI/Starlette,
    а не внутреннее представление
    app.routes.
    """

    path = app.url_path_for(
        "accept_normalized_event"
    )

    assert (
        str(path)
        == "/api/v1/intake/events"
    )


def test_intake_is_present_in_openapi() -> None:
    """
    Intake должен быть частью
    официального API Analysis Module.
    """

    schema = app.openapi()

    assert (
        "/api/v1/intake/events"
        in schema["paths"]
    )

    endpoint = schema["paths"][
        "/api/v1/intake/events"
    ]

    assert (
        "post"
        in endpoint
    )


def test_intake_has_separate_api_tag() -> None:
    """
    Автоматический Intake должен
    быть отделён в Swagger
    от ручных пользовательских API.
    """

    schema = app.openapi()

    operation = schema["paths"][
        "/api/v1/intake/events"
    ]["post"]

    assert (
        "Автоматический приём событий"
        in operation["tags"]
    )


def test_intake_accepts_expected_schema() -> None:
    """
    Проверяет, что OpenAPI описывает
    тело POST-запроса.

    На этом этапе мы не запускаем
    lifespan приложения и аналитические
    модели: фактическая валидация
    NormalizedEvent уже отдельно
    проверяется в test_intake_api.py.
    """

    schema = app.openapi()

    operation = schema["paths"][
        "/api/v1/intake/events"
    ]["post"]

    assert (
        "requestBody"
        in operation
    )

    request_body = (
        operation["requestBody"]
    )

    assert (
        request_body.get(
            "required"
        )
        is True
    )

    content = request_body[
        "content"
    ]

    assert (
        "application/json"
        in content
    )


def test_intake_returns_202_in_openapi() -> None:
    """
    Фиксирует контракт Intake API:

    событие принимается асинхронным
    системным контуром и endpoint
    возвращает HTTP 202 Accepted.
    """

    schema = app.openapi()

    operation = schema["paths"][
        "/api/v1/intake/events"
    ]["post"]

    responses = operation[
        "responses"
    ]

    assert (
        "202"
        in responses
    )