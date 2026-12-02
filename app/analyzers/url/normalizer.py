# import re
# from ipaddress import ip_address
# from urllib.parse import urlsplit, urlunsplit

# import tldextract

# from app.analyzers.url.schemas import NormalizedUrl


# MAX_URL_LENGTH = 2048

# ALLOWED_SCHEMES = {
#     "http",
#     "https",
# }

# SCHEME_PATTERN = re.compile(
#     r"^[a-zA-Z][a-zA-Z0-9+.-]*://"
# )

# # Используем встроенный список публичных доменных зон.
# # suffix_list_urls=() запрещает tldextract обращаться
# # в интернет при первом запуске.
# DOMAIN_EXTRACTOR = tldextract.TLDExtract(
#     suffix_list_urls=()
# )


# class UrlNormalizationError(ValueError):
#     """
#     Ошибка, возникающая при некорректном URL.
#     """


# def normalize_url(raw_url: str) -> NormalizedUrl:
#     """
#     Проверяет и нормализует URL.

#     Функция:
#     1. удаляет пробелы по краям;
#     2. при отсутствии схемы добавляет https://;
#     3. проверяет схему;
#     4. выделяет hostname и порт;
#     5. преобразует Unicode-домен в Punycode;
#     6. определяет IP-адреса;
#     7. удаляет fragment и userinfo из безопасной версии URL.
#     """

#     if raw_url is None:
#         raise UrlNormalizationError(
#             "URL не был передан."
#         )

#     original_url = str(raw_url)
#     prepared_url = original_url.strip()

#     if not prepared_url:
#         raise UrlNormalizationError(
#             "Введите URL-адрес."
#         )

#     if len(prepared_url) > MAX_URL_LENGTH:
#         raise UrlNormalizationError(
#             f"URL слишком длинный. "
#             f"Допустимо не более {MAX_URL_LENGTH} символов."
#         )

#     if any(character.isspace() for character in prepared_url):
#         raise UrlNormalizationError(
#             "URL не должен содержать пробелы."
#         )

#     if "\\" in prepared_url:
#         raise UrlNormalizationError(
#             "URL содержит обратный слеш. "
#             "Для веб-адресов должен использоваться символ /."
#         )

#     used_default_scheme = False

#     if not SCHEME_PATTERN.match(prepared_url):
#         prepared_url = f"https://{prepared_url}"
#         used_default_scheme = True

#     try:
#         parsed = urlsplit(prepared_url)
#     except ValueError as error:
#         raise UrlNormalizationError(
#             "Не удалось разобрать структуру URL."
#         ) from error

#     scheme = parsed.scheme.lower()

#     if scheme not in ALLOWED_SCHEMES:
#         raise UrlNormalizationError(
#             "Поддерживаются только HTTP- и HTTPS-ссылки."
#         )

#     try:
#         raw_hostname = parsed.hostname
#     except ValueError as error:
#         raise UrlNormalizationError(
#             "В URL указано некорректное доменное имя."
#         ) from error

#     if not raw_hostname:
#         raise UrlNormalizationError(
#             "В URL отсутствует доменное имя или IP-адрес."
#         )

#     try:
#         port = parsed.port
#     except ValueError as error:
#         raise UrlNormalizationError(
#             "В URL указан некорректный порт."
#         ) from error

#     raw_hostname = raw_hostname.rstrip(".").lower()

#     has_userinfo = (
#         parsed.username is not None
#         or parsed.password is not None
#     )

#     is_ip = False
#     ip_version = None

#     ip_is_private = False
#     ip_is_loopback = False
#     ip_is_reserved = False

#     try:
#         parsed_ip = ip_address(raw_hostname)

#         is_ip = True
#         ip_version = parsed_ip.version

#         ip_is_private = parsed_ip.is_private
#         ip_is_loopback = parsed_ip.is_loopback
#         ip_is_reserved = parsed_ip.is_reserved

#         ascii_hostname = parsed_ip.compressed

#     except ValueError:
#         try:
#             ascii_hostname = (
#                 raw_hostname
#                 .encode("idna")
#                 .decode("ascii")
#                 .lower()
#             )
#         except UnicodeError as error:
#             raise UrlNormalizationError(
#                 "Доменное имя содержит недопустимые символы."
#             ) from error

#     if is_ip:
#         registered_domain = ascii_hostname
#         subdomain_count = 0
#     else:
#         extracted = DOMAIN_EXTRACTOR(
#             ascii_hostname
#         )

#         if extracted.suffix:
#             registered_domain = (
#                 f"{extracted.domain}.{extracted.suffix}"
#             )
#         else:
#             registered_domain = (
#                 extracted.domain or ascii_hostname
#             )

#         subdomain_parts = [
#             part
#             for part in extracted.subdomain.split(".")
#             if part
#         ]

#         subdomain_count = len(subdomain_parts)

#     path = parsed.path or "/"
#     query = parsed.query

#     if is_ip and ip_version == 6:
#         hostname_for_url = f"[{ascii_hostname}]"
#     else:
#         hostname_for_url = ascii_hostname

#     netloc = hostname_for_url

#     if port is not None:
#         netloc = f"{netloc}:{port}"

#     # Намеренно не включаем userinfo и fragment
#     # в нормализованную безопасную версию.
#     normalized_url = urlunsplit(
#         (
#             scheme,
#             netloc,
#             path,
#             query,
#             "",
#         )
#     )

#     return NormalizedUrl(
#         original_url=original_url,
#         normalized_url=normalized_url,
#         scheme=scheme,
#         hostname=ascii_hostname,
#         registered_domain=registered_domain,
#         path=path,
#         query=query,
#         port=port,
#         used_default_scheme=used_default_scheme,
#         has_userinfo=has_userinfo,
#         is_ip=is_ip,
#         ip_version=ip_version,
#         ip_is_private=ip_is_private,
#         ip_is_loopback=ip_is_loopback,
#         ip_is_reserved=ip_is_reserved,
#         subdomain_count=subdomain_count,
#     )
from __future__ import annotations

import re
import unicodedata

from ipaddress import ip_address
from urllib.parse import urlsplit, urlunsplit

import tldextract

from app.analyzers.url.schemas import (
    NormalizedUrl,
)


MAX_URL_LENGTH = 2048

ALLOWED_SCHEMES = {
    "http",
    "https",
}

SCHEME_PATTERN = re.compile(
    r"^[a-zA-Z][a-zA-Z0-9+.-]*://"
)

DOMAIN_EXTRACTOR = tldextract.TLDExtract(
    suffix_list_urls=()
)


class UrlNormalizationError(ValueError):
    """
    Ошибка пользовательского ввода URL.
    """


def encode_idna_hostname(
    hostname: str,
) -> str:
    """
    Преобразует Unicode-домен
    в техническое ASCII-представление.
    """

    try:
        return (
            hostname
            .encode("idna")
            .decode("ascii")
            .lower()
        )

    except UnicodeError as error:
        raise UrlNormalizationError(
            "Домен содержит недопустимые "
            "или повреждённые Unicode-символы."
        ) from error


def decode_idna_hostname(
    hostname: str,
) -> str:
    """
    Преобразует Punycode обратно
    в понятный пользователю Unicode.
    """

    decoded_labels: list[str] = []

    for label in hostname.split("."):
        if not label:
            continue

        if label.startswith("xn--"):
            try:
                decoded_label = (
                    label
                    .encode("ascii")
                    .decode("idna")
                )

            except UnicodeError:
                decoded_label = label
        else:
            decoded_label = label

        decoded_labels.append(
            decoded_label
        )

    return ".".join(decoded_labels)


def detect_script(
    character: str,
) -> str | None:
    """
    Определяет алфавит Unicode-символа.
    """

    if not character.isalpha():
        return None

    name = unicodedata.name(
        character,
        "",
    )

    known_scripts = (
        "LATIN",
        "CYRILLIC",
        "GREEK",
        "HEBREW",
        "ARABIC",
        "ARMENIAN",
        "GEORGIAN",
        "HIRAGANA",
        "KATAKANA",
        "HANGUL",
        "CJK",
    )

    for script in known_scripts:
        if script in name:
            return script

    return "OTHER"


def detect_hostname_scripts(
    hostname: str,
) -> list[str]:
    """
    Возвращает список алфавитов,
    использованных в имени узла.
    """

    scripts = {
        script
        for character in hostname
        if (
            script := detect_script(
                character
            )
        )
    }

    return sorted(scripts)


def validate_ascii_hostname(
    hostname: str,
    *,
    allow_single_label: bool,
) -> None:
    """
    Проверяет корректность ASCII-hostname.
    """

    if len(hostname) > 253:
        raise UrlNormalizationError(
            "Доменное имя слишком длинное."
        )

    labels = hostname.split(".")

    if (
        not allow_single_label
        and len(labels) < 2
    ):
        raise UrlNormalizationError(
            "Введённое значение не похоже на URL. "
            "Укажите полный домен, например "
            "https://example.com."
        )

    for label in labels:
        if not label:
            raise UrlNormalizationError(
                "Домен содержит пустую часть."
            )

        if len(label) > 63:
            raise UrlNormalizationError(
                "Одна из частей домена "
                "превышает 63 символа."
            )

        if label.startswith("-"):
            raise UrlNormalizationError(
                "Часть домена не может "
                "начинаться с дефиса."
            )

        if label.endswith("-"):
            raise UrlNormalizationError(
                "Часть домена не может "
                "заканчиваться дефисом."
            )

        if not all(
            character.isalnum()
            or character == "-"
            for character in label
        ):
            raise UrlNormalizationError(
                "Домен содержит недопустимые символы."
            )


def looks_like_address_without_scheme(
    prepared_url: str,
) -> bool:
    """
    Определяет, можно ли безопасно
    добавить https:// автоматически.

    Принимаются:
    - домены с точкой;
    - IPv4;
    - IPv6.

    Одиночные слова не принимаются.
    """

    try:
        probe = urlsplit(
            f"//{prepared_url}"
        )
    except ValueError:
        return False

    if (
        probe.username is not None
        or probe.password is not None
    ):
        return False

    try:
        raw_hostname = probe.hostname
    except ValueError:
        return False

    if not raw_hostname:
        return False

    raw_hostname = (
        raw_hostname
        .strip()
        .rstrip(".")
        .lower()
    )

    try:
        ip_address(raw_hostname)
        return True
    except ValueError:
        pass

    try:
        ascii_hostname = encode_idna_hostname(
            raw_hostname
        )
    except UrlNormalizationError:
        return False

    if "." not in ascii_hostname:
        return False

    try:
        validate_ascii_hostname(
            ascii_hostname,
            allow_single_label=False,
        )
    except UrlNormalizationError:
        return False

    last_label = ascii_hostname.rsplit(
        ".",
        maxsplit=1,
    )[-1]

    # Защита от строк вида example.1
    if last_label.isdigit():
        return False

    if (
        len(last_label) < 2
        and not last_label.startswith("xn--")
    ):
        return False

    return True


def normalize_url(
    raw_url: str,
) -> NormalizedUrl:
    """
    Проверяет и нормализует URL.
    """

    if raw_url is None:
        raise UrlNormalizationError(
            "URL не был передан."
        )

    original_url = str(raw_url)
    prepared_url = original_url.strip()

    if not prepared_url:
        raise UrlNormalizationError(
            "Введите URL-адрес."
        )

    if len(prepared_url) > MAX_URL_LENGTH:
        raise UrlNormalizationError(
            f"URL слишком длинный. "
            f"Допустимо не более "
            f"{MAX_URL_LENGTH} символов."
        )

    if any(
        character.isspace()
        for character in prepared_url
    ):
        raise UrlNormalizationError(
            "Поле должно содержать только один URL "
            "без пробелов и переносов строк."
        )

    if "\\" in prepared_url:
        raise UrlNormalizationError(
            "URL содержит обратный слеш. "
            "Используйте символ /."
        )

    if prepared_url.count("://") > 1:
        raise UrlNormalizationError(
            "Обнаружено несколько склеенных URL."
        )

    has_explicit_scheme = bool(
        SCHEME_PATTERN.match(
            prepared_url
        )
    )

    used_default_scheme = False

    if not has_explicit_scheme:
        if not looks_like_address_without_scheme(
            prepared_url
        ):
            raise UrlNormalizationError(
                "Введённое значение не похоже на URL. "
                "Укажите полный домен, например "
                "example.com или https://example.com."
            )

        prepared_url = (
            f"https://{prepared_url}"
        )

        used_default_scheme = True

    try:
        parsed = urlsplit(
            prepared_url
        )
    except ValueError as error:
        raise UrlNormalizationError(
            "Не удалось разобрать структуру URL."
        ) from error

    scheme = parsed.scheme.lower()

    if scheme not in ALLOWED_SCHEMES:
        raise UrlNormalizationError(
            "Поддерживаются только HTTP- "
            "и HTTPS-ссылки."
        )

    try:
        raw_hostname = parsed.hostname
    except ValueError as error:
        raise UrlNormalizationError(
            "В URL указано некорректное "
            "доменное имя."
        ) from error

    if not raw_hostname:
        raise UrlNormalizationError(
            "В URL отсутствует доменное имя "
            "или IP-адрес."
        )

    try:
        port = parsed.port
    except ValueError as error:
        raise UrlNormalizationError(
            "В URL указан некорректный порт."
        ) from error

    raw_hostname = (
        raw_hostname
        .rstrip(".")
        .lower()
    )

    has_userinfo = (
        parsed.username is not None
        or parsed.password is not None
    )

    is_ip = False
    ip_version = None

    ip_is_private = False
    ip_is_loopback = False
    ip_is_reserved = False

    try:
        parsed_ip = ip_address(
            raw_hostname
        )

        is_ip = True
        ip_version = parsed_ip.version

        ip_is_private = (
            parsed_ip.is_private
        )

        ip_is_loopback = (
            parsed_ip.is_loopback
        )

        ip_is_reserved = (
            parsed_ip.is_reserved
        )

        ascii_hostname = (
            parsed_ip.compressed
        )

        unicode_hostname = (
            ascii_hostname
        )

    except ValueError:
        ascii_hostname = (
            encode_idna_hostname(
                raw_hostname
            )
        )

        validate_ascii_hostname(
            ascii_hostname,
            allow_single_label=(
                has_explicit_scheme
            ),
        )

        unicode_hostname = (
            decode_idna_hostname(
                ascii_hostname
            )
        )

    if is_ip:
        registered_domain = (
            ascii_hostname
        )

        unicode_registered_domain = (
            ascii_hostname
        )

        subdomain_count = 0

    else:
        extracted = DOMAIN_EXTRACTOR(
            ascii_hostname
        )

        if extracted.suffix:
            registered_domain = (
                f"{extracted.domain}."
                f"{extracted.suffix}"
            )
        else:
            registered_domain = (
                extracted.domain
                or ascii_hostname
            )

        unicode_registered_domain = (
            decode_idna_hostname(
                registered_domain
            )
        )

        subdomain_parts = [
            part
            for part
            in extracted.subdomain.split(".")
            if part
        ]

        subdomain_count = len(
            subdomain_parts
        )

    scripts = detect_hostname_scripts(
        unicode_hostname
    )

    is_internationalized = (
        unicode_hostname
        != ascii_hostname
        or "xn--" in ascii_hostname
    )

    has_mixed_scripts = (
        len(scripts) > 1
    )

    path = parsed.path or "/"
    query = parsed.query

    if is_ip and ip_version == 6:
        hostname_for_url = (
            f"[{ascii_hostname}]"
        )
    else:
        hostname_for_url = (
            ascii_hostname
        )

    netloc = hostname_for_url

    if port is not None:
        netloc = f"{netloc}:{port}"

    normalized_url = urlunsplit(
        (
            scheme,
            netloc,
            path,
            query,
            "",
        )
    )

    return NormalizedUrl(
        original_url=original_url,
        normalized_url=normalized_url,
        scheme=scheme,
        hostname=ascii_hostname,
        unicode_hostname=(
            unicode_hostname
        ),
        registered_domain=(
            registered_domain
        ),
        unicode_registered_domain=(
            unicode_registered_domain
        ),
        path=path,
        query=query,
        port=port,
        used_default_scheme=(
            used_default_scheme
        ),
        has_userinfo=has_userinfo,
        is_ip=is_ip,
        ip_version=ip_version,
        ip_is_private=ip_is_private,
        ip_is_loopback=(
            ip_is_loopback
        ),
        ip_is_reserved=(
            ip_is_reserved
        ),
        subdomain_count=(
            subdomain_count
        ),
        is_internationalized=(
            is_internationalized
        ),
        scripts=scripts,
        has_mixed_scripts=(
            has_mixed_scripts
        ),
    )