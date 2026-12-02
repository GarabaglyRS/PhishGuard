# from __future__ import annotations

# import os
# import re
# import time

# from dataclasses import dataclass
# from pathlib import Path
# from typing import Literal

# import requests

# from dotenv import load_dotenv

# from app.analyzers.url.schemas import (
#     NormalizedUrl,
#     ThreatIntelMatch,
# )


# PROJECT_ROOT = Path(__file__).resolve().parents[3]

# load_dotenv(
#     PROJECT_ROOT / ".env"
# )


# GOOGLE_SAFE_BROWSING_ENDPOINT = (
#     "https://safebrowsing.googleapis.com/"
#     "v5/urls:search"
# )


# DURATION_PATTERN = re.compile(
#     r"^(?P<seconds>\d+(?:\.\d+)?)s$"
# )


# THREAT_TYPE_NAMES = {
#     "SOCIAL_ENGINEERING": (
#         "социальная инженерия или фишинг"
#     ),
#     "MALWARE": "вредоносное программное обеспечение",
#     "UNWANTED_SOFTWARE": "нежелательное программное обеспечение",
#     "POTENTIALLY_HARMFUL_APPLICATION": (
#         "потенциально опасное приложение"
#     ),
# }


# @dataclass(frozen=True)
# class GoogleSafeBrowsingResult:
#     """
#     Внутренний результат одного обращения
#     к Google Safe Browsing.
#     """

#     status: Literal[
#         "available",
#         "unavailable",
#         "disabled",
#     ]

#     matched: bool
#     risk_score: int | None

#     matches: tuple[
#         ThreatIntelMatch,
#         ...,
#     ]

#     cache_duration: str | None
#     message: str


# _GOOGLE_CACHE: dict[
#     str,
#     tuple[
#         float,
#         GoogleSafeBrowsingResult,
#     ],
# ] = {}


# def read_boolean_setting(
#     setting_name: str,
#     *,
#     default: bool,
# ) -> bool:
#     """
#     Читает логическую настройку из окружения.
#     """

#     raw_value = os.getenv(
#         setting_name
#     )

#     if raw_value is None:
#         return default

#     return (
#         raw_value.strip().lower()
#         in {
#             "true",
#             "1",
#             "yes",
#             "on",
#         }
#     )


# def get_timeout_seconds() -> float:
#     """
#     Возвращает сетевой timeout.
#     """

#     raw_value = os.getenv(
#         "GOOGLE_SAFE_BROWSING_TIMEOUT_SECONDS",
#         "8",
#     )

#     try:
#         timeout = float(
#             raw_value
#         )
#     except ValueError:
#         return 8.0

#     return max(
#         1.0,
#         min(
#             timeout,
#             30.0,
#         ),
#     )


# def parse_cache_duration(
#     raw_duration: str | None,
# ) -> float:
#     """
#     Преобразует длительность Google вида
#     '300s' или '3.5s' в секунды.

#     При отсутствии значения используется
#     небольшой резервный интервал.
#     """

#     if not raw_duration:
#         return 300.0

#     match = DURATION_PATTERN.match(
#         raw_duration.strip()
#     )

#     if match is None:
#         return 300.0

#     return max(
#         1.0,
#         float(
#             match.group(
#                 "seconds"
#             )
#         ),
#     )


# def clear_google_safe_browsing_cache() -> None:
#     """
#     Очищает локальный кэш результатов.
#     """

#     _GOOGLE_CACHE.clear()


# def get_cached_result(
#     normalized_url: str,
# ) -> GoogleSafeBrowsingResult | None:
#     """
#     Возвращает действующий результат из кэша.
#     """

#     cached = _GOOGLE_CACHE.get(
#         normalized_url
#     )

#     if cached is None:
#         return None

#     expires_at, result = cached

#     if time.monotonic() >= expires_at:
#         _GOOGLE_CACHE.pop(
#             normalized_url,
#             None,
#         )

#         return None

#     return result


# def cache_result(
#     *,
#     normalized_url: str,
#     result: GoogleSafeBrowsingResult,
# ) -> None:
#     """
#     Сохраняет результат на время,
#     указанное Google.
#     """

#     ttl_seconds = parse_cache_duration(
#         result.cache_duration
#     )

#     _GOOGLE_CACHE[
#         normalized_url
#     ] = (
#         time.monotonic()
#         + ttl_seconds,
#         result,
#     )


# def get_http_error_message(
#     error: requests.RequestException,
# ) -> str:
#     """
#     Формирует безопасное сообщение об ошибке,
#     не включая API-ключ.
#     """

#     response = error.response

#     if response is None:
#         return (
#             "Не удалось подключиться "
#             "к Google Safe Browsing."
#         )

#     status_code = response.status_code

#     try:
#         response_data = response.json()

#         api_message = str(
#             response_data
#             .get(
#                 "error",
#                 {},
#             )
#             .get(
#                 "message",
#                 "",
#             )
#         ).strip()

#     except ValueError:
#         api_message = ""

#     if api_message:
#         return (
#             f"Google Safe Browsing вернул "
#             f"HTTP {status_code}: "
#             f"{api_message}"
#         )

#     return (
#         f"Google Safe Browsing вернул "
#         f"HTTP {status_code}."
#     )


# def analyze_url_with_google_safe_browsing(
#     url: NormalizedUrl,
# ) -> GoogleSafeBrowsingResult:
#     """
#     Проверяет URL по Google Safe Browsing v5.

#     Пустой список threats означает только то,
#     что URL не найден в известных списках Google.
#     Это не считается доказательством безопасности.
#     """

#     enabled = read_boolean_setting(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         default=False,
#     )

#     if not enabled:
#         return GoogleSafeBrowsingResult(
#             status="disabled",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=None,
#             message=(
#                 "Google Safe Browsing отключён "
#                 "в настройках приложения."
#             ),
#         )

#     api_key = os.getenv(
#         "GOOGLE_SAFE_BROWSING_API_KEY",
#         "",
#     ).strip()

#     if not api_key:
#         return GoogleSafeBrowsingResult(
#             status="unavailable",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=None,
#             message=(
#                 "Google Safe Browsing включён, "
#                 "но API-ключ не настроен."
#             ),
#         )

#     cached_result = get_cached_result(
#         url.normalized_url
#     )

#     if cached_result is not None:
#         return cached_result

#     try:
#         response = requests.get(
#             GOOGLE_SAFE_BROWSING_ENDPOINT,
#             params={
#                 "key": api_key,
#                 "urls": url.normalized_url,

#         # Системный параметр Google.
#         # Символ $ важен: он явно задаёт
#         # JSON-формат ответа.
#                 "$alt": "json",
#             },
#             headers={
#                 "Accept": "application/json",
#             },
#             timeout=get_timeout_seconds(),
#         )


#         response.raise_for_status()

#         data = response.json()

#     except requests.Timeout:
#         return GoogleSafeBrowsingResult(
#             status="unavailable",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=None,
#             message=(
#                 "Google Safe Browsing "
#                 "не ответил за отведённое время."
#             ),
#         )

#     except requests.RequestException as error:
#         return GoogleSafeBrowsingResult(
#             status="unavailable",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=None,
#             message=get_http_error_message(
#                 error
#             ),
#         )

#     except ValueError:
#         return GoogleSafeBrowsingResult(
#             status="unavailable",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=None,
#             message=(
#                 "Google Safe Browsing вернул "
#                 "ответ в неожиданном формате."
#             ),
#         )

#     raw_threats = data.get(
#         "threats",
#         [],
#     )

#     cache_duration = data.get(
#         "cacheDuration"
#     )

#     matches: list[
#         ThreatIntelMatch
#     ] = []

#     for raw_threat in raw_threats:
#         raw_types = raw_threat.get(
#             "threatTypes",
#             [],
#         )

#         threat_types = [
#             str(threat_type)
#             for threat_type in raw_types
#         ]

#         translated_types = [
#             THREAT_TYPE_NAMES.get(
#                 threat_type,
#                 threat_type,
#             )
#             for threat_type in threat_types
#         ]

#         returned_url = str(
#             raw_threat.get(
#                 "url",
#                 url.normalized_url,
#             )
#         )

#         description = (
#             "Google Safe Browsing обнаружил "
#             "известную угрозу"
#         )

#         if translated_types:
#             description += (
#                 ": "
#                 + ", ".join(
#                     translated_types
#                 )
#             )

#         description += "."

#         matches.append(
#             ThreatIntelMatch(
#                 indicator_type="url",
#                 indicator=returned_url,
#                 score=100,
#                 source=(
#                     "google_safe_browsing_v5"
#                 ),
#                 description=description,
#             )
#         )

#     if matches:
#         result = GoogleSafeBrowsingResult(
#             status="available",
#             matched=True,
#             risk_score=100,
#             matches=tuple(
#                 matches
#             ),
#             cache_duration=(
#                 cache_duration
#             ),
#             message=(
#                 "URL найден в списках "
#                 "известных угроз Google."
#             ),
#         )

#     else:
#         result = GoogleSafeBrowsingResult(
#             status="available",
#             matched=False,
#             risk_score=None,
#             matches=tuple(),
#             cache_duration=(
#                 cache_duration
#             ),
#             message=(
#                 "Google Safe Browsing "
#                 "не обнаружил совпадений. "
#                 "Это не гарантирует "
#                 "безопасность URL."
#             ),
#         )

#     cache_result(
#         normalized_url=(
#             url.normalized_url
#         ),
#         result=result,
#     )

#     return result

from __future__ import annotations

import os
import re
import time

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Literal

import requests

from dotenv import load_dotenv

from app.analyzers.url.schemas import (
    NormalizedUrl,
    ThreatIntelMatch,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

load_dotenv(
    PROJECT_ROOT / ".env"
)


GOOGLE_SAFE_BROWSING_ENDPOINT = (
    "https://safebrowsing.googleapis.com/"
    "v5/urls:search"
)


DURATION_PATTERN = re.compile(
    r"^(?P<seconds>\d+(?:\.\d+)?)s$"
)


THREAT_TYPE_BY_NUMBER = {
    0: "THREAT_TYPE_UNSPECIFIED",
    1: "MALWARE",
    2: "SOCIAL_ENGINEERING",
    3: "UNWANTED_SOFTWARE",
    4: "POTENTIALLY_HARMFUL_APPLICATION",
}


THREAT_TYPE_NAMES = {
    "THREAT_TYPE_UNSPECIFIED": "неуточнённая угроза",
    "SOCIAL_ENGINEERING": (
        "социальная инженерия или фишинг"
    ),
    "MALWARE": (
        "вредоносное программное обеспечение"
    ),
    "UNWANTED_SOFTWARE": (
        "нежелательное программное обеспечение"
    ),
    "POTENTIALLY_HARMFUL_APPLICATION": (
        "потенциально опасное приложение"
    ),
}


class ProtobufDecodeError(ValueError):
    """
    Ошибка разбора бинарного ответа Safe Browsing v5.
    """


@dataclass(frozen=True)
class ParsedThreat:
    """
    Одна угроза из бинарного ответа Google.
    """

    url: str
    threat_types: tuple[str, ...]


@dataclass(frozen=True)
class ParsedSearchUrlsResponse:
    """
    Разобранный ответ метода v5/urls:search.
    """

    threats: tuple[ParsedThreat, ...]
    cache_duration: str | None


@dataclass(frozen=True)
class GoogleSafeBrowsingResult:
    """
    Внутренний результат одного обращения
    к Google Safe Browsing.
    """

    status: Literal[
        "available",
        "unavailable",
        "disabled",
    ]

    matched: bool
    risk_score: int | None

    matches: tuple[
        ThreatIntelMatch,
        ...,
    ]

    cache_duration: str | None
    message: str


_GOOGLE_CACHE: dict[
    str,
    tuple[
        float,
        GoogleSafeBrowsingResult,
    ],
] = {}


def read_boolean_setting(
    setting_name: str,
    *,
    default: bool,
) -> bool:
    """
    Читает логическую настройку из окружения.
    """

    raw_value = os.getenv(
        setting_name
    )

    if raw_value is None:
        return default

    return (
        raw_value.strip().lower()
        in {
            "true",
            "1",
            "yes",
            "on",
        }
    )


def get_timeout_seconds() -> float:
    """
    Возвращает сетевой timeout.
    """

    raw_value = os.getenv(
        "GOOGLE_SAFE_BROWSING_TIMEOUT_SECONDS",
        "8",
    )

    try:
        timeout = float(
            raw_value
        )
    except ValueError:
        return 8.0

    return max(
        1.0,
        min(
            timeout,
            30.0,
        ),
    )


def parse_cache_duration(
    raw_duration: str | None,
) -> float:
    """
    Преобразует длительность вида
    '300s' или '3.5s' в секунды.
    """

    if not raw_duration:
        return 300.0

    match = DURATION_PATTERN.match(
        raw_duration.strip()
    )

    if match is None:
        return 300.0

    return max(
        1.0,
        float(
            match.group(
                "seconds"
            )
        ),
    )


def clear_google_safe_browsing_cache() -> None:
    """
    Очищает локальный кэш результатов.
    """

    _GOOGLE_CACHE.clear()


def get_cached_result(
    normalized_url: str,
) -> GoogleSafeBrowsingResult | None:
    """
    Возвращает действующий результат из кэша.
    """

    cached = _GOOGLE_CACHE.get(
        normalized_url
    )

    if cached is None:
        return None

    expires_at, result = cached

    if time.monotonic() >= expires_at:
        _GOOGLE_CACHE.pop(
            normalized_url,
            None,
        )

        return None

    return result


def cache_result(
    *,
    normalized_url: str,
    result: GoogleSafeBrowsingResult,
) -> None:
    """
    Сохраняет результат на время,
    указанное Google.
    """

    ttl_seconds = parse_cache_duration(
        result.cache_duration
    )

    _GOOGLE_CACHE[
        normalized_url
    ] = (
        time.monotonic()
        + ttl_seconds,
        result,
    )


def _read_varint(
    data: bytes,
    offset: int,
) -> tuple[int, int]:
    """
    Читает protobuf-varint начиная с offset.
    """

    value = 0
    shift = 0

    while offset < len(data):
        current_byte = data[offset]
        offset += 1

        value |= (
            current_byte & 0x7F
        ) << shift

        if not (
            current_byte & 0x80
        ):
            return value, offset

        shift += 7

        if shift >= 70:
            raise ProtobufDecodeError(
                "Слишком длинное varint-значение."
            )

    raise ProtobufDecodeError(
        "Бинарный ответ завершился внутри varint."
    )


def _iter_protobuf_fields(
    data: bytes,
) -> Iterator[
    tuple[int, int, int | bytes]
]:
    """
    Перебирает поля protobuf без generated-классов.

    Для Safe Browsing нам нужны wire-типы 0 и 2,
    но неизвестные fixed32/fixed64 также корректно
    пропускаются.
    """

    offset = 0

    while offset < len(data):
        key, offset = _read_varint(
            data,
            offset,
        )

        field_number = key >> 3
        wire_type = key & 0x07

        if field_number == 0:
            raise ProtobufDecodeError(
                "Обнаружено protobuf-поле с номером 0."
            )

        if wire_type == 0:
            value, offset = _read_varint(
                data,
                offset,
            )

            yield (
                field_number,
                wire_type,
                value,
            )

        elif wire_type == 1:
            end = offset + 8

            if end > len(data):
                raise ProtobufDecodeError(
                    "Повреждённое fixed64-поле."
                )

            yield (
                field_number,
                wire_type,
                data[offset:end],
            )

            offset = end

        elif wire_type == 2:
            length, offset = _read_varint(
                data,
                offset,
            )

            end = offset + length

            if end > len(data):
                raise ProtobufDecodeError(
                    "Повреждённое length-delimited поле."
                )

            yield (
                field_number,
                wire_type,
                data[offset:end],
            )

            offset = end

        elif wire_type == 5:
            end = offset + 4

            if end > len(data):
                raise ProtobufDecodeError(
                    "Повреждённое fixed32-поле."
                )

            yield (
                field_number,
                wire_type,
                data[offset:end],
            )

            offset = end

        else:
            raise ProtobufDecodeError(
                f"Неподдерживаемый protobuf wire type: "
                f"{wire_type}."
            )


def _parse_packed_varints(
    data: bytes,
) -> list[int]:
    """
    Разбирает packed repeated enum/int поле.
    """

    values: list[int] = []
    offset = 0

    while offset < len(data):
        value, offset = _read_varint(
            data,
            offset,
        )

        values.append(
            value
        )

    return values


def _parse_threat_message(
    data: bytes,
) -> ParsedThreat:
    """
    Разбирает вложенное сообщение ThreatUrl.

    Поле 1 — URL.
    Поле 2 — repeated ThreatType.
    """

    returned_url = ""
    threat_type_numbers: list[int] = []

    for (
        field_number,
        wire_type,
        value,
    ) in _iter_protobuf_fields(data):
        if (
            field_number == 1
            and wire_type == 2
            and isinstance(value, bytes)
        ):
            try:
                returned_url = value.decode(
                    "utf-8"
                )
            except UnicodeDecodeError as error:
                raise ProtobufDecodeError(
                    "URL в ответе Google не является UTF-8."
                ) from error

        elif field_number == 2:
            if (
                wire_type == 0
                and isinstance(value, int)
            ):
                threat_type_numbers.append(
                    value
                )

            elif (
                wire_type == 2
                and isinstance(value, bytes)
            ):
                threat_type_numbers.extend(
                    _parse_packed_varints(
                        value
                    )
                )

    threat_types = tuple(
        THREAT_TYPE_BY_NUMBER.get(
            number,
            f"UNKNOWN_THREAT_TYPE_{number}",
        )
        for number in threat_type_numbers
    )

    return ParsedThreat(
        url=returned_url,
        threat_types=threat_types,
    )


def _parse_duration_message(
    data: bytes,
) -> str | None:
    """
    Разбирает google.protobuf.Duration.
    """

    seconds = 0
    nanos = 0
    has_value = False

    for (
        field_number,
        wire_type,
        value,
    ) in _iter_protobuf_fields(data):
        if (
            wire_type != 0
            or not isinstance(value, int)
        ):
            continue

        if field_number == 1:
            seconds = value
            has_value = True

        elif field_number == 2:
            nanos = value
            has_value = True

    if not has_value:
        return None

    total_seconds = (
        float(seconds)
        + float(nanos) / 1_000_000_000
    )

    if total_seconds.is_integer():
        return f"{int(total_seconds)}s"

    return (
        f"{total_seconds:.9f}"
        .rstrip("0")
        .rstrip(".")
        + "s"
    )


def parse_search_urls_response(
    data: bytes,
) -> ParsedSearchUrlsResponse:
    """
    Разбирает бинарный SearchUrlsResponse v5.

    Поле 1 — repeated ThreatUrl threats.
    Поле 2 — google.protobuf.Duration cache_duration.
    """

    threats: list[ParsedThreat] = []
    cache_duration: str | None = None

    for (
        field_number,
        wire_type,
        value,
    ) in _iter_protobuf_fields(data):
        if (
            wire_type != 2
            or not isinstance(value, bytes)
        ):
            continue

        if field_number == 1:
            threats.append(
                _parse_threat_message(
                    value
                )
            )

        elif field_number == 2:
            cache_duration = (
                _parse_duration_message(
                    value
                )
            )

    return ParsedSearchUrlsResponse(
        threats=tuple(threats),
        cache_duration=cache_duration,
    )


def _parse_json_compatible_response(
    response: requests.Response,
) -> ParsedSearchUrlsResponse:
    """
    Поддерживает JSON только для unit-тестов
    и возможных совместимых шлюзов.

    Настоящий endpoint v5 обычно возвращает protobuf.
    """

    data = response.json()

    raw_threats = data.get(
        "threats",
        [],
    )

    threats = tuple(
        ParsedThreat(
            url=str(
                raw_threat.get(
                    "url",
                    "",
                )
            ),
            threat_types=tuple(
                str(threat_type)
                for threat_type
                in raw_threat.get(
                    "threatTypes",
                    [],
                )
            ),
        )
        for raw_threat in raw_threats
    )

    return ParsedSearchUrlsResponse(
        threats=threats,
        cache_duration=data.get(
            "cacheDuration"
        ),
    )


def _decode_success_response(
    response: requests.Response,
) -> ParsedSearchUrlsResponse:
    """
    Выбирает разбор JSON или protobuf.
    """

    headers = getattr(
        response,
        "headers",
        {},
    )

    content_type = str(
        headers.get(
            "Content-Type",
            "",
        )
    ).lower()

    if "json" in content_type:
        return _parse_json_compatible_response(
            response
        )

    content = getattr(
        response,
        "content",
        None,
    )

    # Сохраняет совместимость с уже созданными
    # unit-тестами FakeResponse, где есть json(),
    # но ещё нет content и headers.
    if content is None:
        return _parse_json_compatible_response(
            response
        )

    return parse_search_urls_response(
        bytes(content)
    )


def get_http_error_message(
    error: requests.RequestException,
) -> str:
    """
    Формирует безопасное сообщение об ошибке,
    не включая API-ключ.
    """

    response = error.response

    if response is None:
        return (
            "Не удалось подключиться "
            "к Google Safe Browsing."
        )

    status_code = response.status_code

    try:
        response_data = response.json()

        api_message = str(
            response_data
            .get(
                "error",
                {},
            )
            .get(
                "message",
                "",
            )
        ).strip()

    except ValueError:
        api_message = ""

    if api_message:
        return (
            f"Google Safe Browsing вернул "
            f"HTTP {status_code}: "
            f"{api_message}"
        )

    return (
        f"Google Safe Browsing вернул "
        f"HTTP {status_code}."
    )


def analyze_url_with_google_safe_browsing(
    url: NormalizedUrl,
) -> GoogleSafeBrowsingResult:
    """
    Проверяет URL по Google Safe Browsing v5.

    Метод v5/urls:search возвращает бинарный protobuf.
    Пустой список threats означает только отсутствие
    URL в известных списках Google.
    """

    enabled = read_boolean_setting(
        "GOOGLE_SAFE_BROWSING_ENABLED",
        default=False,
    )

    if not enabled:
        return GoogleSafeBrowsingResult(
            status="disabled",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=None,
            message=(
                "Google Safe Browsing отключён "
                "в настройках приложения."
            ),
        )

    api_key = os.getenv(
        "GOOGLE_SAFE_BROWSING_API_KEY",
        "",
    ).strip()

    if not api_key:
        return GoogleSafeBrowsingResult(
            status="unavailable",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=None,
            message=(
                "Google Safe Browsing включён, "
                "но API-ключ не настроен."
            ),
        )

    cached_result = get_cached_result(
        url.normalized_url
    )

    if cached_result is not None:
        return cached_result

    try:
        response = requests.get(
            GOOGLE_SAFE_BROWSING_ENDPOINT,
            params={
                "key": api_key,
                "urls": url.normalized_url,
            },
            headers={
                "Accept": "application/x-protobuf",
            },
            timeout=get_timeout_seconds(),
        )

        response.raise_for_status()

        parsed_response = (
            _decode_success_response(
                response
            )
        )

    except requests.Timeout:
        return GoogleSafeBrowsingResult(
            status="unavailable",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=None,
            message=(
                "Google Safe Browsing "
                "не ответил за отведённое время."
            ),
        )

    except requests.RequestException as error:
        return GoogleSafeBrowsingResult(
            status="unavailable",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=None,
            message=get_http_error_message(
                error
            ),
        )

    except (
        ProtobufDecodeError,
        ValueError,
    ) as error:
        return GoogleSafeBrowsingResult(
            status="unavailable",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=None,
            message=(
                "Google Safe Browsing ответил, "
                "но бинарный ответ не удалось разобрать: "
                f"{error}"
            ),
        )

    matches: list[
        ThreatIntelMatch
    ] = []

    for parsed_threat in parsed_response.threats:
        translated_types = [
            THREAT_TYPE_NAMES.get(
                threat_type,
                threat_type,
            )
            for threat_type
            in parsed_threat.threat_types
        ]

        returned_url = (
            parsed_threat.url
            or url.normalized_url
        )

        description = (
            "Google Safe Browsing обнаружил "
            "известную угрозу"
        )

        if translated_types:
            description += (
                ": "
                + ", ".join(
                    translated_types
                )
            )

        description += "."

        matches.append(
            ThreatIntelMatch(
                indicator_type="url",
                indicator=returned_url,
                score=100,
                source=(
                    "google_safe_browsing_v5"
                ),
                description=description,
            )
        )

    if matches:
        result = GoogleSafeBrowsingResult(
            status="available",
            matched=True,
            risk_score=100,
            matches=tuple(
                matches
            ),
            cache_duration=(
                parsed_response.cache_duration
            ),
            message=(
                "URL найден в списках "
                "известных угроз Google."
            ),
        )

    else:
        result = GoogleSafeBrowsingResult(
            status="available",
            matched=False,
            risk_score=None,
            matches=tuple(),
            cache_duration=(
                parsed_response.cache_duration
            ),
            message=(
                "Google Safe Browsing "
                "не обнаружил совпадений. "
                "Это не гарантирует "
                "безопасность URL."
            ),
        )

    cache_result(
        normalized_url=(
            url.normalized_url
        ),
        result=result,
    )

    return result