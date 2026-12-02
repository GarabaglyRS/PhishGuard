# from __future__ import annotations

# from typing import Any

# from app.analyzers.url.google_safe_browsing import (
#     analyze_url_with_google_safe_browsing,
#     clear_google_safe_browsing_cache,
# )
# from app.analyzers.url.normalizer import (
#     normalize_url,
# )


# class FakeResponse:
#     """
#     Тестовая замена HTTP-ответа.
#     """

#     def __init__(
#         self,
#         data: dict[str, Any],
#         status_code: int = 200,
#     ) -> None:
#         self._data = data
#         self.status_code = status_code

#     def raise_for_status(
#         self,
#     ) -> None:
#         return None

#     def json(
#         self,
#     ) -> dict[str, Any]:
#         return self._data


# def test_google_provider_without_key_is_unavailable(
#     monkeypatch,
# ) -> None:
#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         "true",
#     )

#     monkeypatch.delenv(
#         "GOOGLE_SAFE_BROWSING_API_KEY",
#         raising=False,
#     )

#     clear_google_safe_browsing_cache()

#     normalized = normalize_url(
#         "https://example.com"
#     )

#     result = (
#         analyze_url_with_google_safe_browsing(
#             normalized
#         )
#     )

#     assert result.status == "unavailable"
#     assert result.matched is False


# def test_google_provider_no_match(
#     monkeypatch,
# ) -> None:
#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         "true",
#     )

#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_API_KEY",
#         "test-api-key",
#     )

#     def fake_get(
#         *args,
#         **kwargs,
#     ) -> FakeResponse:
#         return FakeResponse(
#             {
#                 "threats": [],
#                 "cacheDuration": "300s",
#             }
#         )

#     monkeypatch.setattr(
#         (
#             "app.analyzers.url."
#             "google_safe_browsing."
#             "requests.get"
#         ),
#         fake_get,
#     )

#     clear_google_safe_browsing_cache()

#     normalized = normalize_url(
#         "https://example.com"
#     )

#     result = (
#         analyze_url_with_google_safe_browsing(
#             normalized
#         )
#     )

#     assert result.status == "available"
#     assert result.matched is False
#     assert result.risk_score is None


# def test_google_provider_detects_threat(
#     monkeypatch,
# ) -> None:
#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_ENABLED",
#         "true",
#     )

#     monkeypatch.setenv(
#         "GOOGLE_SAFE_BROWSING_API_KEY",
#         "test-api-key",
#     )

#     def fake_get(
#         *args,
#         **kwargs,
#     ) -> FakeResponse:
#         return FakeResponse(
#             {
#                 "threats": [
#                     {
#                         "url": (
#                             "http://dangerous."
#                             "example/login"
#                         ),
#                         "threatTypes": [
#                             "SOCIAL_ENGINEERING",
#                         ],
#                     }
#                 ],
#                 "cacheDuration": "300s",
#             }
#         )

#     monkeypatch.setattr(
#         (
#             "app.analyzers.url."
#             "google_safe_browsing."
#             "requests.get"
#         ),
#         fake_get,
#     )

#     clear_google_safe_browsing_cache()

#     normalized = normalize_url(
#         "http://dangerous.example/login"
#     )

#     result = (
#         analyze_url_with_google_safe_browsing(
#             normalized
#         )
#     )

#     assert result.status == "available"
#     assert result.matched is True
#     assert result.risk_score == 100
#     assert len(result.matches) == 1

#     assert (
#         result.matches[0].source
#         == "google_safe_browsing_v5"
#     )

from app.analyzers.url.google_safe_browsing import (
    parse_search_urls_response,
)


def encode_varint(value: int) -> bytes:
    result = bytearray()

    while True:
        current = value & 0x7F
        value >>= 7

        if value:
            result.append(current | 0x80)
        else:
            result.append(current)
            return bytes(result)


def encode_length_delimited(
    field_number: int,
    payload: bytes,
) -> bytes:
    key = (field_number << 3) | 2

    return (
        encode_varint(key)
        + encode_varint(len(payload))
        + payload
    )


def encode_varint_field(
    field_number: int,
    value: int,
) -> bytes:
    key = field_number << 3

    return (
        encode_varint(key)
        + encode_varint(value)
    )


def test_binary_safe_browsing_response_is_parsed() -> None:
    returned_url = (
        b"testsafebrowsing.appspot.com/"
        b"s/phishing.html"
    )

    threat_message = (
        encode_length_delimited(
            1,
            returned_url,
        )
        + encode_length_delimited(
            2,
            encode_varint(2),
        )
    )

    duration_message = (
        encode_varint_field(
            1,
            300,
        )
    )

    response_body = (
        encode_length_delimited(
            1,
            threat_message,
        )
        + encode_length_delimited(
            2,
            duration_message,
        )
    )

    result = parse_search_urls_response(
        response_body
    )

    assert len(result.threats) == 1

    assert (
        result.threats[0].url
        == returned_url.decode("utf-8")
    )

    assert (
        result.threats[0].threat_types
        == ("SOCIAL_ENGINEERING",)
    )

    assert result.cache_duration == "300s"