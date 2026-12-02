from __future__ import annotations

from app.analyzers.email.schemas import (
    EmailEvidence,
    ParsedEmailMessage,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)


def normalize_registered_domain(
    domain: str | None,
) -> str | None:
    """
    Приводит hostname email-адреса
    к зарегистрированному домену.

    Пример:

    mail.example.com
        ->
    example.com

    bounce.example.com
        ->
    example.com
    """

    if not domain:
        return None

    prepared = (
        domain
        .strip()
        .lower()
        .rstrip(".")
    )

    if not prepared:
        return None

    try:
        normalized = normalize_url(
            f"https://{prepared}/"
        )

        return (
            normalized
            .registered_domain
            .lower()
        )

    except (
        UrlNormalizationError,
        ValueError,
    ):
        # Если домен нестандартный,
        # безопаснее оставить его как есть,
        # чем потерять сигнал полностью.
        return prepared


def get_registered_domains(
    addresses,
) -> set[str]:
    """
    Возвращает зарегистрированные домены
    email-адресов.
    """

    domains: set[str] = set()

    for address in addresses:
        registered_domain = (
            normalize_registered_domain(
                address.domain
            )
        )

        if registered_domain:
            domains.add(
                registered_domain
            )

    return domains


def evaluate_sender_identity(
    email: ParsedEmailMessage,
) -> list[
    EmailEvidence
]:
    """
    Проверяет согласованность
    идентификаторов отправителя.

    Сравниваются именно зарегистрированные
    домены, а не полные hostname.
    """

    evidence: list[
        EmailEvidence
    ] = []

    from_domains = (
        get_registered_domains(
            email.from_addresses
        )
    )

    reply_to_domains = (
        get_registered_domains(
            email.reply_to_addresses
        )
    )

    return_path_domains = (
        get_registered_domains(
            email.return_path_addresses
        )
    )

    if not email.from_addresses:
        evidence.append(
            EmailEvidence(
                code="EMAIL_FROM_MISSING",
                category="identity",
                title=(
                    "Отсутствует адрес отправителя"
                ),
                description=(
                    "В письме не удалось определить "
                    "адрес из заголовка From."
                ),
                score=15,
                severity="medium",
            )
        )

    if (
        from_domains
        and reply_to_domains
        and from_domains.isdisjoint(
            reply_to_domains
        )
    ):
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_FROM_REPLY_TO_MISMATCH"
                ),
                category="identity",
                title=(
                    "From и Reply-To используют "
                    "разные зарегистрированные домены"
                ),
                description=(
                    "Ответ на письмо будет направлен "
                    "на зарегистрированный домен, "
                    "отличный от домена видимого "
                    "отправителя."
                ),
                score=25,
                severity="medium",
            )
        )

    if (
        from_domains
        and return_path_domains
        and from_domains.isdisjoint(
            return_path_domains
        )
    ):
        evidence.append(
            EmailEvidence(
                code=(
                    "EMAIL_FROM_RETURN_PATH_MISMATCH"
                ),
                category="identity",
                title=(
                    "From и Return-Path используют "
                    "разные зарегистрированные домены"
                ),
                description=(
                    "Технический адрес возврата "
                    "относится к другому "
                    "зарегистрированному домену. "
                    "У легитимных почтовых сервисов "
                    "такое возможно, поэтому "
                    "признак имеет ограниченный вес."
                ),
                score=10,
                severity="low",
            )
        )

    return evidence


def evaluate_authentication_results(
    email: ParsedEmailMessage,
) -> list[
    EmailEvidence
]:
    """
    Анализирует результаты SPF/DKIM/DMARC,
    содержащиеся в самом EML.

    Эти значения рассматриваются как
    информация из заголовков, а не как
    независимо выполненная проверка.
    """

    evidence: list[
        EmailEvidence
    ] = []

    authentication = (
        email.authentication
    )

    spf_results = set(
        authentication.spf_results
    )

    dkim_results = set(
        authentication.dkim_results
    )

    dmarc_results = set(
        authentication.dmarc_results
    )

    if "fail" in spf_results:
        evidence.append(
            EmailEvidence(
                code="EMAIL_SPF_FAIL",
                category="authentication",
                title=(
                    "В заголовках указан SPF fail"
                ),
                description=(
                    "Authentication-Results или "
                    "Received-SPF содержит "
                    "заявленный результат SPF=fail."
                ),
                score=15,
                severity="medium",
            )
        )

    elif "softfail" in spf_results:
        evidence.append(
            EmailEvidence(
                code="EMAIL_SPF_SOFTFAIL",
                category="authentication",
                title=(
                    "В заголовках указан SPF softfail"
                ),
                description=(
                    "В EML присутствует заявленный "
                    "результат SPF=softfail."
                ),
                score=8,
                severity="low",
            )
        )

    elif (
        "permerror" in spf_results
        or "temperror" in spf_results
    ):
        evidence.append(
            EmailEvidence(
                code="EMAIL_SPF_ERROR",
                category="authentication",
                title=(
                    "Ошибка проверки SPF "
                    "в заголовках письма"
                ),
                description=(
                    "В EML указано, что SPF-проверка "
                    "завершилась технической ошибкой."
                ),
                score=6,
                severity="low",
            )
        )

    if "fail" in dkim_results:
        evidence.append(
            EmailEvidence(
                code="EMAIL_DKIM_FAIL",
                category="authentication",
                title=(
                    "В заголовках указан DKIM fail"
                ),
                description=(
                    "Authentication-Results содержит "
                    "заявленный результат DKIM=fail."
                ),
                score=15,
                severity="medium",
            )
        )

    elif (
        "permerror" in dkim_results
        or "temperror" in dkim_results
    ):
        evidence.append(
            EmailEvidence(
                code="EMAIL_DKIM_ERROR",
                category="authentication",
                title=(
                    "Ошибка проверки DKIM "
                    "в заголовках письма"
                ),
                description=(
                    "В EML указано, что DKIM-проверка "
                    "завершилась технической ошибкой."
                ),
                score=6,
                severity="low",
            )
        )

    if "fail" in dmarc_results:
        evidence.append(
            EmailEvidence(
                code="EMAIL_DMARC_FAIL",
                category="authentication",
                title=(
                    "В заголовках указан DMARC fail"
                ),
                description=(
                    "Authentication-Results содержит "
                    "заявленный результат DMARC=fail."
                ),
                score=30,
                severity="high",
            )
        )

    elif (
        "permerror" in dmarc_results
        or "temperror" in dmarc_results
    ):
        evidence.append(
            EmailEvidence(
                code="EMAIL_DMARC_ERROR",
                category="authentication",
                title=(
                    "Ошибка проверки DMARC "
                    "в заголовках письма"
                ),
                description=(
                    "В EML указано, что DMARC-проверка "
                    "завершилась технической ошибкой."
                ),
                score=8,
                severity="low",
            )
        )

    return evidence


def evaluate_email_headers(
    email: ParsedEmailMessage,
) -> list[
    EmailEvidence
]:
    """
    Выполняет все текущие проверки
    заголовков письма.
    """

    evidence = [
        *evaluate_sender_identity(
            email
        ),
        *evaluate_authentication_results(
            email
        ),
    ]

    evidence.sort(
        key=lambda item: (
            item.score,
            item.code,
        ),
        reverse=True,
    )

    return evidence