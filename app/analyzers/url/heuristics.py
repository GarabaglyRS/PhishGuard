import re

from app.analyzers.url.schemas import (
    Evidence,
    NormalizedUrl,
)


SUSPICIOUS_TLDS = {
    "xyz",
    "top",
    "club",
    "click",
    "work",
    "support",
    "live",
    "info",
    "tk",
    "ml",
    "ga",
    "cf",
    "gq",
}

SHORTENING_SERVICES = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "is.gd",
    "cutt.ly",
    "rb.gy",
    "shorturl.at",
}

SUSPICIOUS_KEYWORDS = {
    "login",
    "signin",
    "verify",
    "verification",
    "secure",
    "security",
    "account",
    "update",
    "password",
    "payment",
    "bank",
    "wallet",
    "confirm",
    "unlock",
    "support",
    "bonus",
    "gift",
    "free",
}


def evaluate_url_heuristics(
    url: NormalizedUrl,
) -> list[Evidence]:
    """
    Применяет набор объяснимых эвристических правил.

    Каждое сработавшее правило возвращает отдельный
    объект Evidence.
    """

    evidence: list[Evidence] = []

    full_url_lower = url.normalized_url.lower()
    hostname_lower = url.hostname.lower()

    # HTTP не является доказательством фишинга,
    # но соединение не защищено TLS.
    if url.scheme == "http":
        evidence.append(
            Evidence(
                code="URL_HTTP_SCHEME",
                title="Используется HTTP",
                description=(
                    "Соединение не защищено HTTPS. "
                    "Само по себе это не доказывает фишинг, "
                    "но повышает риск."
                ),
                score=10,
                severity="low",
            )
        )

    # Пример:
    # http://google.com@phishing.example
    if url.has_userinfo:
        evidence.append(
            Evidence(
                code="URL_USERINFO_PRESENT",
                title="В URL присутствуют учётные данные",
                description=(
                    "Ссылка содержит часть вида login:password@host. "
                    "Она может использоваться для маскировки "
                    "реального домена."
                ),
                score=30,
                severity="high",
            )
        )

    if url.is_ip:
        evidence.append(
            Evidence(
                code="URL_IP_AS_HOST",
                title="IP-адрес вместо доменного имени",
                description=(
                    "В качестве узла используется IP-адрес. "
                    "Такие ссылки сложнее визуально проверить."
                ),
                score=25,
                severity="high",
            )
        )

    if url.ip_is_private:
        evidence.append(
            Evidence(
                code="URL_PRIVATE_IP",
                title="Используется частный IP-адрес",
                description=(
                    "URL указывает на локальный или внутренний "
                    "сетевой диапазон."
                ),
                score=30,
                severity="high",
            )
        )

    if url.ip_is_loopback:
        evidence.append(
            Evidence(
                code="URL_LOOPBACK_IP",
                title="Используется loopback-адрес",
                description=(
                    "Ссылка указывает на текущий компьютер, "
                    "например 127.0.0.1."
                ),
                score=35,
                severity="high",
            )
        )

    if url.ip_is_reserved:
        evidence.append(
            Evidence(
                code="URL_RESERVED_IP",
                title="Используется зарезервированный IP",
                description=(
                    "Адрес относится к специальному "
                    "или зарезервированному диапазону."
                ),
                score=20,
                severity="medium",
            )
        )

    if (
        hostname_lower == "localhost"
        or hostname_lower.endswith(".localhost")
        or hostname_lower.endswith(".local")
    ):
        evidence.append(
            Evidence(
                code="URL_LOCAL_HOSTNAME",
                title="Локальное имя узла",
                description=(
                    "Ссылка указывает на локальный ресурс, "
                    "а не на обычный публичный домен."
                ),
                score=40,
                severity="high",
            )
        )

    if not url.is_ip and "." in hostname_lower:
        tld = hostname_lower.rsplit(".", maxsplit=1)[-1]

        if tld in SUSPICIOUS_TLDS:
            evidence.append(
                Evidence(
                    code="URL_SUSPICIOUS_TLD",
                    title="Потенциально рискованная доменная зона",
                    description=(
                        f"Используется доменная зона .{tld}, "
                        "которая часто встречается в массовых "
                        "вредоносных кампаниях."
                    ),
                    score=15,
                    severity="medium",
                )
            )

    if url.registered_domain in SHORTENING_SERVICES:
        evidence.append(
            Evidence(
                code="URL_SHORTENER",
                title="Сервис сокращения ссылок",
                description=(
                    "Сокращённая ссылка скрывает конечный адрес. "
                    "На следующем этапе система сможет безопасно "
                    "раскрывать редиректы."
                ),
                score=15,
                severity="medium",
            )
        )

    found_keywords = sorted(
        keyword
        for keyword in SUSPICIOUS_KEYWORDS
        if keyword in full_url_lower
    )

    if found_keywords:
        keyword_score = min(
            5 * len(found_keywords),
            20,
        )

        evidence.append(
            Evidence(
                code="URL_SUSPICIOUS_KEYWORDS",
                title="Подозрительные слова",
                description=(
                    "В URL обнаружены слова: "
                    + ", ".join(found_keywords)
                    + "."
                ),
                score=keyword_score,
                severity=(
                    "medium"
                    if keyword_score >= 10
                    else "low"
                ),
            )
        )

    if url.subdomain_count >= 5:
        evidence.append(
            Evidence(
                code="URL_MANY_SUBDOMAINS",
                title="Очень много поддоменов",
                description=(
                    f"Обнаружено поддоменов: "
                    f"{url.subdomain_count}. "
                    "Длинная цепочка может скрывать "
                    "основной зарегистрированный домен."
                ),
                score=20,
                severity="high",
            )
        )

    elif url.subdomain_count >= 3:
        evidence.append(
            Evidence(
                code="URL_MULTIPLE_SUBDOMAINS",
                title="Несколько уровней поддоменов",
                description=(
                    f"Обнаружено поддоменов: "
                    f"{url.subdomain_count}."
                ),
                score=10,
                severity="medium",
            )
        )

    hyphen_count = hostname_lower.count("-")

    if hyphen_count >= 4:
        evidence.append(
            Evidence(
                code="URL_MANY_HYPHENS",
                title="Большое количество дефисов",
                description=(
                    f"В доменном имени обнаружено дефисов: "
                    f"{hyphen_count}."
                ),
                score=10,
                severity="medium",
            )
        )

    if re.search(
        r"%[0-9a-fA-F]{2}",
        url.normalized_url,
    ):
        evidence.append(
            Evidence(
                code="URL_PERCENT_ENCODING",
                title="Процентное кодирование",
                description=(
                    "URL содержит закодированные символы вида %2F. "
                    "Они могут затруднять визуальную проверку адреса."
                ),
                score=10,
                severity="medium",
            )
        )

    if len(url.normalized_url) > 250:
        evidence.append(
            Evidence(
                code="URL_VERY_LONG",
                title="Очень длинный URL",
                description=(
                    f"Длина URL составляет "
                    f"{len(url.normalized_url)} символов."
                ),
                score=15,
                severity="medium",
            )
        )

    elif len(url.normalized_url) > 120:
        evidence.append(
            Evidence(
                code="URL_LONG",
                title="Длинный URL",
                description=(
                    f"Длина URL составляет "
                    f"{len(url.normalized_url)} символов."
                ),
                score=8,
                severity="low",
            )
        )

    if url.is_internationalized:
        evidence.append(
            Evidence(
                code=(
                    "URL_INTERNATIONALIZED_DOMAIN"
                ),
                title=(
                    "Интернационализированный домен"
                ),
                description=(
                    "Домен содержит Unicode-символы. "
                    f"Читаемая форма: "
                    f"{url.unicode_hostname}. "
                    f"Техническая форма: "
                    f"{url.hostname}."
                ),
                score=8,
                severity="low",
            )
        )

    if url.has_mixed_scripts:
        evidence.append(
            Evidence(
                code="URL_MIXED_SCRIPTS",
                title=(
                    "В домене смешаны алфавиты"
                ),
                description=(
                    "Использованы символы нескольких "
                    "алфавитов: "
                    + ", ".join(url.scripts)
                    + ". Это может применяться для "
                    "визуальной подмены букв."
                ),
                score=35,
                severity="high",
            )
        )

    if (
        not url.is_ip
        and "." not in url.hostname
    ):
        evidence.append(
            Evidence(
                code="URL_SINGLE_LABEL_HOST",
                title=(
                    "Односоставное имя узла"
                ),
                description=(
                    "Адрес не является обычным "
                    "публичным доменом. Возможно, "
                    "это локальное или внутреннее имя."
                ),
                score=20,
                severity="medium",
            )
        )

    if (
        url.port is not None
        and url.port not in {80, 443}
    ):
        evidence.append(
            Evidence(
                code="URL_UNUSUAL_PORT",
                title="Необычный сетевой порт",
                description=(
                    f"В URL явно указан порт {url.port}."
                ),
                score=10,
                severity="medium",
            )
        )

    digit_count = sum(
        character.isdigit()
        for character in hostname_lower
    )

    hostname_length = max(
        len(hostname_lower),
        1,
    )

    digit_ratio = digit_count / hostname_length

    if digit_count >= 4 and digit_ratio >= 0.30:
        evidence.append(
            Evidence(
                code="URL_MANY_DIGITS",
                title="Большая доля цифр в домене",
                description=(
                    "Доменное имя содержит необычно "
                    "большое количество цифр."
                ),
                score=10,
                severity="medium",
            )
        )

    return evidence