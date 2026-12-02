from fastapi.testclient import (
    TestClient,
)

from app.main import app


def test_admin_dashboard_is_rendered() -> None:

    with TestClient(
        app
    ) as client:

        response = client.get(
            "/admin"
        )

    assert (
        response.status_code
        == 200
    )

    # -----------------------------------------
    # Основная административная страница
    # -----------------------------------------

    assert (
        "Административный раздел"
        in response.text
    )

    assert (
        "Глобальный журнал системы"
        in response.text
    )

    # -----------------------------------------
    # Административная навигация
    # -----------------------------------------

    assert (
        'href="/history"'
        in response.text
    )

    assert (
        'href="/history/text"'
        in response.text
    )

    assert (
        'href="/history/email"'
        in response.text
    )

    assert (
        'href="/history/files"'
        in response.text
    )

    # -----------------------------------------
    # Пользовательская история не должна
    # находиться в admin navigation.
    #
    # Само словосочетание «Мои проверки»
    # может встречаться в поясняющем тексте,
    # поэтому проверяем именно ссылку.
    # -----------------------------------------

    assert (
        'href="/my-checks"'
        not in response.text
    )

    # -----------------------------------------
    # Из admin можно вернуться
    # в пользовательскую часть.
    # -----------------------------------------

    assert (
        "Пользовательская часть"
        in response.text
    )