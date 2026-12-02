# from __future__ import annotations

# import os

# import requests

# from dotenv import load_dotenv


# load_dotenv()


# ENDPOINT = (
#     "https://safebrowsing.googleapis.com/"
#     "v5/urls:search"
# )

# TEST_URL = (
#     "http://testsafebrowsing.appspot.com/"
#     "s/phishing.html"
# )


# def mask_key(
#     api_key: str,
# ) -> str:
#     """
#     Скрывает большую часть API-ключа
#     перед выводом в терминал.
#     """

#     if len(api_key) < 10:
#         return "***"

#     return (
#         api_key[:5]
#         + "..."
#         + api_key[-4:]
#     )


# def main() -> None:
#     """
#     Проверяет настройки и выполняет
#     один диагностический запрос.
#     """

#     enabled = os.getenv(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         "false",
#     ).strip().lower()

#     api_key = os.getenv(
#         "GOOGLE_SAFE_BROWSING_API_KEY",
#         "",
#     ).strip()

#     print("=" * 60)
#     print("ПРОВЕРКА GOOGLE SAFE BROWSING")
#     print("=" * 60)

#     print(
#         f"Включён в .env: {enabled}"
#     )

#     print(
#         "API-ключ найден:",
#         bool(api_key),
#     )

#     if api_key:
#         print(
#             "Маскированный ключ:",
#             mask_key(api_key),
#         )

#     if enabled not in {
#         "true",
#         "1",
#         "yes",
#         "on",
#     }:
#         print(
#             "\nОШИБКА: "
#             "GOOGLE_SAFE_BROWSING_ENABLED "
#             "не установлен в true."
#         )

#         return

#     if not api_key:
#         print(
#             "\nОШИБКА: "
#             "GOOGLE_SAFE_BROWSING_API_KEY "
#             "не найден."
#         )

#         return

#     try:
#         response = requests.get(
#             ENDPOINT,
#             params={
#                 "key": api_key,
#                 "urls": TEST_URL,

#         # Не alt, а системный параметр $alt.
#                 "$alt": "json",
#             },
#             headers={
#                 "Accept": "application/json",
#             },
#             timeout=10,
#         )

#     except requests.Timeout:
#         print(
#             "\nОШИБКА: Google не ответил "
#             "за 10 секунд."
#         )

#         return

#     except requests.RequestException as error:
#         print(
#             "\nСЕТЕВАЯ ОШИБКА:",
#             type(error).__name__,
#             str(error),
#         )

#         return

#     print(
#         "\nHTTP-статус:",
#         response.status_code,
#     )
#     print(
#     "Content-Type:",
#     response.headers.get(
#         "Content-Type",
#         "не указан",
#     ),
# )
#     print(
#     "Фактический адрес запроса:",
#     response.url.replace(
#         api_key,
#         "***",
#     ),
# )

#     try:
#         data = response.json()

#     except ValueError:
#         print(
#             "Ответ не является JSON:"
#         )

#         print(
#             response.text[:1000]
#         )

#         return

#     if response.status_code != 200:
#         print(
#             "Ответ Google с ошибкой:"
#         )

#         print(data)

#         return

#     threats = data.get(
#         "threats",
#         [],
#     )

#     print(
#         "Количество совпадений:",
#         len(threats),
#     )

#     if threats:
#         print(
#             "\nУСПЕХ: API работает "
#             "и тестовая угроза обнаружена."
#         )

#         for threat in threats:
#             print(
#                 "- URL:",
#                 threat.get("url"),
#             )

#             print(
#                 "  Типы:",
#                 threat.get(
#                     "threatTypes",
#                     [],
#                 ),
#             )

#     else:
#         print(
#             "\nAPI ответил успешно, "
#             "но тестовая угроза не найдена."
#         )

#         print(
#             "Сам ключ работает; "
#             "нужно отдельно проверить "
#             "формат запроса или тестовый URL."
#         )


# if __name__ == "__main__":
#     main()

from __future__ import annotations

import os

import requests

from dotenv import load_dotenv

from app.analyzers.url.google_safe_browsing import (
    ProtobufDecodeError,
    parse_search_urls_response,
)


load_dotenv()


ENDPOINT = (
    "https://safebrowsing.googleapis.com/"
    "v5/urls:search"
)

TEST_URL = (
    "http://testsafebrowsing.appspot.com/"
    "s/phishing.html"
)


def mask_key(
    api_key: str,
) -> str:
    """
    Скрывает большую часть API-ключа.
    """

    if len(api_key) < 10:
        return "***"

    return (
        api_key[:5]
        + "..."
        + api_key[-4:]
    )


def main() -> None:
    """
    Проверяет настройки и выполняет
    один диагностический запрос v5.
    """

    enabled = os.getenv(
        "GOOGLE_SAFE_BROWSING_ENABLED",
        "false",
    ).strip().lower()

    api_key = os.getenv(
        "GOOGLE_SAFE_BROWSING_API_KEY",
        "",
    ).strip()

    print("=" * 60)
    print("ПРОВЕРКА GOOGLE SAFE BROWSING")
    print("=" * 60)

    print(
        f"Включён в .env: {enabled}"
    )

    print(
        "API-ключ найден:",
        bool(api_key),
    )

    if api_key:
        print(
            "Маскированный ключ:",
            mask_key(api_key),
        )

    if enabled not in {
        "true",
        "1",
        "yes",
        "on",
    }:
        print(
            "\nОШИБКА: "
            "GOOGLE_SAFE_BROWSING_ENABLED "
            "не установлен в true."
        )

        return

    if not api_key:
        print(
            "\nОШИБКА: "
            "GOOGLE_SAFE_BROWSING_API_KEY "
            "не найден."
        )

        return

    try:
        response = requests.get(
            ENDPOINT,
            params={
                "key": api_key,
                "urls": TEST_URL,
            },
            headers={
                "Accept": "application/x-protobuf",
            },
            timeout=10,
        )

    except requests.Timeout:
        print(
            "\nОШИБКА: Google не ответил "
            "за 10 секунд."
        )

        return

    except requests.RequestException as error:
        print(
            "\nСЕТЕВАЯ ОШИБКА:",
            type(error).__name__,
            str(error),
        )

        return

    print(
        "\nHTTP-статус:",
        response.status_code,
    )

    print(
        "Content-Type:",
        response.headers.get(
            "Content-Type",
            "не указан",
        ),
    )

    print(
        "Размер ответа:",
        len(response.content),
        "байт",
    )

    print(
        "Фактический адрес запроса:",
        response.url.replace(
            api_key,
            "***",
        ),
    )

    if response.status_code != 200:
        try:
            print(
                "Ответ Google с ошибкой:"
            )

            print(
                response.json()
            )

        except ValueError:
            print(
                "Тело ошибки не является JSON."
            )

            print(
                response.text[:1000]
            )

        return

    try:
        parsed = parse_search_urls_response(
            response.content
        )

    except ProtobufDecodeError as error:
        print(
            "\nОШИБКА РАЗБОРА PROTOBUF:",
            str(error),
        )

        print(
            "Первые байты ответа (hex):",
            response.content[:100].hex(),
        )

        return

    print(
        "Cache duration:",
        parsed.cache_duration,
    )

    print(
        "Количество совпадений:",
        len(parsed.threats),
    )

    if parsed.threats:
        print(
            "\nУСПЕХ: API работает "
            "и тестовая угроза обнаружена."
        )

        for threat in parsed.threats:
            print(
                "- URL:",
                threat.url,
            )

            print(
                "  Типы:",
                list(
                    threat.threat_types
                ),
            )

    else:
        print(
            "\nAPI работает, но совпадений нет."
        )

        print(
            "Для официального тестового URL "
            "обычно ожидается совпадение."
        )


if __name__ == "__main__":
    main()