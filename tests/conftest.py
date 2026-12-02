# import pytest

# from app.analyzers.url.google_safe_browsing import (
#     clear_google_safe_browsing_cache,
# )


# @pytest.fixture(autouse=True)
# def disable_external_google_requests(
#     monkeypatch,
# ):
#     """
#     Обычные автоматические тесты
#     не должны зависеть от интернета
#     и настоящего API-ключа.
#     """

#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         "false",
#     )

#     clear_google_safe_browsing_cache()

#     yield

#     clear_google_safe_browsing_cache()

import pytest

from app.analyzers.text.nlp_service import (
    reset_text_nlp_service,
)
from app.analyzers.url.google_safe_browsing import (
    clear_google_safe_browsing_cache,
)


@pytest.fixture(autouse=True)
def disable_external_services(
    monkeypatch,
):
    """
    Unit-тесты не должны зависеть
    от интернета и тяжёлых моделей.
    """

    monkeypatch.setenv(
        "GOOGLE_SAFE_BROWSING_ENABLED",
        "false",
    )

    monkeypatch.setenv(
        "TEXT_NLP_ENABLED",
        "false",
    )

    clear_google_safe_browsing_cache()

    reset_text_nlp_service()

    yield

    clear_google_safe_browsing_cache()

    reset_text_nlp_service()