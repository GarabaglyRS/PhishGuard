from __future__ import annotations

import math
import re

from collections import Counter
from typing import Any

import numpy as np
import pandas as pd

from app.analyzers.url.heuristics import (
    SHORTENING_SERVICES,
    SUSPICIOUS_KEYWORDS,
    SUSPICIOUS_TLDS,
)
from app.analyzers.url.schemas import (
    NormalizedUrl,
)


PERCENT_ENCODING_PATTERN = re.compile(
    r"%[0-9a-fA-F]{2}"
)


FEATURE_NAMES_WITH_HTTPS = [
    "url_length",
    "hostname_length",
    "registered_domain_length",
    "path_length",
    "query_length",
    "num_dots",
    "num_hyphens",
    "num_underscores",
    "num_slashes",
    "num_question_marks",
    "num_equal_signs",
    "num_at_signs",
    "num_percent_encodings",
    "num_digits_url",
    "num_letters_url",
    "digit_to_letter_ratio",
    "hostname_digit_count",
    "hostname_digit_ratio",
    "subdomain_count",
    "max_hostname_label_length",
    "average_hostname_label_length",
    "hostname_entropy",
    "is_https",
    "has_userinfo",
    "is_ip",
    "has_explicit_port",
    "has_unusual_port",
    "has_suspicious_tld",
    "is_shortening_service",
    "suspicious_keyword_count",
    "path_depth",
    "query_parameter_count",
    "has_double_slash_in_path",
    "is_internationalized",
    "has_mixed_scripts",
]

FEATURE_NAMES_NO_HTTPS = [
    name
    for name in FEATURE_NAMES_WITH_HTTPS
    if name != "is_https"
]


def shannon_entropy(
    value: str,
) -> float:
    """
    Рассчитывает энтропию символов строки.
    """

    if not value:
        return 0.0

    counts = Counter(value)
    length = len(value)

    return float(
        -sum(
            (count / length)
            * math.log2(count / length)
            for count in counts.values()
        )
    )


def safe_bool(
    value: Any,
) -> bool:
    """
    Корректно преобразует значения CSV
    в логический тип.
    """

    if pd.isna(value):
        return False

    if isinstance(value, str):
        return (
            value.strip().lower()
            in {"1", "true", "yes"}
        )

    return bool(value)


def extract_ml_features_from_parts(
    *,
    original_url: str,
    normalized_url: str,
    scheme: str,
    hostname: str,
    registered_domain: str,
    path: str,
    query: str,
    port: int | None,
    has_userinfo: bool,
    is_ip: bool,
    subdomain_count: int,
    is_internationalized: bool,
    has_mixed_scripts: bool,
) -> dict[str, float]:
    """
    Извлекает только локальные лексические признаки.

    Функция не выполняет сетевые запросы и поэтому
    одинаково применяется при обучении и при анализе.
    """

    original_url = str(original_url)
    normalized_url = str(normalized_url)
    hostname = str(hostname).lower()
    registered_domain = str(
        registered_domain
    ).lower()
    path = str(path or "/")
    query = str(query or "")

    url_lower = normalized_url.lower()

    letters_count = sum(
        character.isalpha()
        for character in normalized_url
    )

    digits_count = sum(
        character.isdigit()
        for character in normalized_url
    )

    hostname_digits = sum(
        character.isdigit()
        for character in hostname
    )

    hostname_labels = [
        label
        for label in hostname.split(".")
        if label
    ]

    label_lengths = [
        len(label)
        for label in hostname_labels
    ]

    max_label_length = (
        max(label_lengths)
        if label_lengths
        else 0
    )

    average_label_length = (
        sum(label_lengths)
        / len(label_lengths)
        if label_lengths
        else 0.0
    )

    tld = (
        registered_domain.rsplit(
            ".",
            maxsplit=1,
        )[-1]
        if "." in registered_domain
        else ""
    )

    suspicious_keyword_count = sum(
        keyword in url_lower
        for keyword in SUSPICIOUS_KEYWORDS
    )

    query_parameter_count = (
        query.count("&") + 1
        if query
        else 0
    )

    path_depth = len(
        [
            segment
            for segment in path.split("/")
            if segment
        ]
    )

    return {
        "url_length": float(
            len(normalized_url)
        ),
        "hostname_length": float(
            len(hostname)
        ),
        "registered_domain_length": float(
            len(registered_domain)
        ),
        "path_length": float(
            len(path)
        ),
        "query_length": float(
            len(query)
        ),
        "num_dots": float(
            normalized_url.count(".")
        ),
        "num_hyphens": float(
            normalized_url.count("-")
        ),
        "num_underscores": float(
            normalized_url.count("_")
        ),
        "num_slashes": float(
            normalized_url.count("/")
        ),
        "num_question_marks": float(
            normalized_url.count("?")
        ),
        "num_equal_signs": float(
            normalized_url.count("=")
        ),
        "num_at_signs": float(
            original_url.count("@")
        ),
        "num_percent_encodings": float(
            len(
                PERCENT_ENCODING_PATTERN.findall(
                    normalized_url
                )
            )
        ),
        "num_digits_url": float(
            digits_count
        ),
        "num_letters_url": float(
            letters_count
        ),
        "digit_to_letter_ratio": float(
            digits_count
            / (letters_count + 1)
        ),
        "hostname_digit_count": float(
            hostname_digits
        ),
        "hostname_digit_ratio": float(
            hostname_digits
            / max(len(hostname), 1)
        ),
        "subdomain_count": float(
            subdomain_count
        ),
        "max_hostname_label_length": float(
            max_label_length
        ),
        "average_hostname_label_length": float(
            average_label_length
        ),
        "hostname_entropy": float(
            shannon_entropy(hostname)
        ),
        "is_https": float(
            scheme.lower() == "https"
        ),
        "has_userinfo": float(
            has_userinfo
        ),
        "is_ip": float(
            is_ip
        ),
        "has_explicit_port": float(
            port is not None
        ),
        "has_unusual_port": float(
            port is not None
            and port not in {80, 443}
        ),
        "has_suspicious_tld": float(
            tld in SUSPICIOUS_TLDS
        ),
        "is_shortening_service": float(
            registered_domain
            in SHORTENING_SERVICES
        ),
        "suspicious_keyword_count": float(
            suspicious_keyword_count
        ),
        "path_depth": float(
            path_depth
        ),
        "query_parameter_count": float(
            query_parameter_count
        ),
        "has_double_slash_in_path": float(
            "//" in path
        ),
        "is_internationalized": float(
            is_internationalized
        ),
        "has_mixed_scripts": float(
            has_mixed_scripts
        ),
    }


def extract_ml_features(
    normalized: NormalizedUrl,
) -> dict[str, float]:
    """
    Извлекает признаки из результата
    рабочего URL-нормализатора.
    """

    return extract_ml_features_from_parts(
        original_url=normalized.original_url,
        normalized_url=(
            normalized.normalized_url
        ),
        scheme=normalized.scheme,
        hostname=normalized.hostname,
        registered_domain=(
            normalized.registered_domain
        ),
        path=normalized.path,
        query=normalized.query,
        port=normalized.port,
        has_userinfo=(
            normalized.has_userinfo
        ),
        is_ip=normalized.is_ip,
        subdomain_count=(
            normalized.subdomain_count
        ),
        is_internationalized=(
            normalized.is_internationalized
        ),
        has_mixed_scripts=(
            normalized.has_mixed_scripts
        ),
    )


def build_feature_frame(
    data: pd.DataFrame,
) -> pd.DataFrame:
    """
    Создаёт матрицу признаков из очищенного CSV.
    """

    matrix = np.empty(
        (
            len(data),
            len(FEATURE_NAMES_WITH_HTTPS),
        ),
        dtype=np.float32,
    )

    for position, row in enumerate(
        data.itertuples(index=False),
        start=0,
    ):
        port = (
            None
            if pd.isna(row.port)
            else int(row.port)
        )

        features = (
            extract_ml_features_from_parts(
                original_url=row.original_url,
                normalized_url=row.normalized_url,
                scheme=row.scheme,
                hostname=row.hostname,
                registered_domain=(
                    row.registered_domain
                ),
                path=row.path,
                query=(
                    ""
                    if pd.isna(row.query)
                    else row.query
                ),
                port=port,
                has_userinfo=safe_bool(
                    row.has_userinfo
                ),
                is_ip=safe_bool(
                    row.is_ip
                ),
                subdomain_count=int(
                    row.subdomain_count
                ),
                is_internationalized=safe_bool(
                    row.is_internationalized
                ),
                has_mixed_scripts=safe_bool(
                    row.has_mixed_scripts
                ),
            )
        )

        matrix[position] = [
            features[name]
            for name
            in FEATURE_NAMES_WITH_HTTPS
        ]

        if (
            position > 0
            and position % 25_000 == 0
        ):
            print(
                f"Извлечены признаки: "
                f"{position}/{len(data)}"
            )

    return pd.DataFrame(
        matrix,
        columns=FEATURE_NAMES_WITH_HTTPS,
    )