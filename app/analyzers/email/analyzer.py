from __future__ import annotations

import hashlib

from app.analyzers.email.attachment_rules import (
    evaluate_attachments,
)
from app.analyzers.email.eml_parser import (
    parse_eml_bytes,
)
from app.analyzers.email.header_rules import (
    evaluate_email_headers,
)
from app.analyzers.email.schemas import (
    EmailAnalysisResult,
    EmailVerdict,
)
from app.analyzers.text.analyzer import (
    analyze_embedded_url,
    analyze_text,
)
from app.analyzers.url.normalizer import (
    UrlNormalizationError,
    normalize_url,
)
from app.services.email_risk_engine import (
    calculate_email_risk,
)
from app.services.text_risk_engine import (
    calculate_combined_text_risk,
)

from app.analyzers.email.attachment_content_analyzer import (
    analyze_pdf_email_attachments,
)

from app.analyzers.email.eml_parser import (
    parse_eml_attachment_payloads,
)

from app.analyzers.email.eml_parser import (
    parse_eml_attachment_payloads,
    parse_eml_bytes,
)

def determine_email_verdict(
    score: int,
) -> tuple[
    str,
    EmailVerdict,
    str,
]:
    """
    Определяет итоговый уровень риска.
    """

    if score >= 60:
        return (
            "high",
            EmailVerdict.PHISHING,
            (
                "Письмо содержит серьёзные "
                "признаки фишинга или социальной "
                "инженерии. Не выполняйте действия "
                "из письма без независимой проверки "
                "отправителя."
            ),
        )

    if score >= 25:
        return (
            "medium",
            EmailVerdict.SUSPICIOUS,
            (
                "В письме обнаружены подозрительные "
                "признаки. Проверьте отправителя, "
                "ссылки и вложения перед дальнейшими "
                "действиями."
            ),
        )

    return (
        "low",
        EmailVerdict.LEGITIMATE,
        (
            "Явные признаки высокого риска "
            "не обнаружены. Это не является "
            "гарантией безопасности письма."
        ),
    )


def build_text_for_analysis(
    *,
    subject: str,
    body_text: str,
) -> str:
    """
    Формирует текст для Text Analyzer.

    Тема письма тоже важна:
    фишинговое давление может находиться
    именно в Subject.
    """

    parts: list[str] = []

    prepared_subject = (
        subject.strip()
    )

    prepared_body = (
        body_text.strip()
    )

    if prepared_subject:
        parts.append(
            (
                "Тема письма: "
                f"{prepared_subject}"
            )
        )

    if prepared_body:
        parts.append(
            prepared_body
        )

    return "\n\n".join(
        parts
    ).strip()


def calculate_text_component_score(
    text_analysis,
) -> int:
    """
    Рассчитывает текстовый компонент
    БЕЗ риска URL.

    Это важно, чтобы один и тот же URL
    не учитывался дважды:
    внутри Text Analyzer и отдельно
    в URL-компоненте Email Analyzer.
    """

    if text_analysis is None:
        return 0

    nlp_score = None

    if (
        text_analysis
        .nlp_analysis
        .status
        == "available"
    ):
        nlp_score = (
            text_analysis.nlp_score
        )

    return calculate_combined_text_risk(
        text_score=(
            text_analysis.text_score
        ),
        nlp_score=nlp_score,
        url_score=0,
    )


def merge_email_urls(
    *,
    text_analysis,
    html_links: list[str],
):
    """
    Объединяет:

    - URL, найденные Text Analyzer;
    - реальные href из HTML.

    Повторный URL анализируется
    только один раз.
    """

    results = []

    normalized_seen: set[str] = set()

    if text_analysis is not None:
        for item in (
            text_analysis.urls
        ):
            normalized_key = (
                item.normalized_url
            )

            if (
                normalized_key
                in normalized_seen
            ):
                continue

            normalized_seen.add(
                normalized_key
            )

            results.append(
                item
            )

    for raw_url in html_links:
        try:
            normalized = normalize_url(
                raw_url
            )

        except UrlNormalizationError:
            continue

        normalized_key = (
            normalized.normalized_url
        )

        if (
            normalized_key
            in normalized_seen
        ):
            continue

        try:
            analyzed_url = (
                analyze_embedded_url(
                    raw_url
                )
            )

        except UrlNormalizationError:
            continue

        normalized_seen.add(
            analyzed_url.normalized_url
        )

        results.append(
            analyzed_url
        )

    results.sort(
        key=lambda item: (
            item.score,
            item.hostname,
        ),
        reverse=True,
    )

    return results


def analyze_email(
    raw_eml: bytes,
) -> EmailAnalysisResult:
    """
    Выполняет комплексный анализ EML.

    Последовательность:
    1. безопасный MIME-разбор;
    2. анализ заголовков;
    3. Text Analyzer;
    4. URL Analyzer;
    5. метаданные вложений;
    6. Email Risk Engine.
    """

    parsed = parse_eml_bytes(
        raw_eml
    )
    attachment_payloads = (
    parse_eml_attachment_payloads(
        raw_eml
    )
)

    # -----------------------------------------
    # 1. Заголовки
    # -----------------------------------------

    header_evidence = (
        evaluate_email_headers(
            parsed
        )
    )

    header_score = min(
        sum(
            item.score
            for item
            in header_evidence
        ),
        100,
    )

    # -----------------------------------------
    # 2. Текст письма
    # -----------------------------------------

    combined_text = (
        build_text_for_analysis(
            subject=parsed.subject,
            body_text=parsed.body_text,
        )
    )

    text_analysis = None

    if combined_text:
        text_analysis = analyze_text(
            combined_text
        )

    text_score = (
        calculate_text_component_score(
            text_analysis
        )
    )

    # -----------------------------------------
    # 3. Все URL
    # -----------------------------------------

    urls = merge_email_urls(
        text_analysis=text_analysis,
        html_links=parsed.html_links,
    )

    url_score = max(
        (
            item.score
            for item in urls
        ),
        default=0,
    )

    # -----------------------------------------
    # 4. Вложения
    # -----------------------------------------

    attachment_evidence = (
    evaluate_attachments(
        parsed.attachments
    )
)


# -----------------------------------------
# Статический риск имени / типа вложения
# -----------------------------------------

    attachment_metadata_score = min(
        sum(
            item.score
            for item
            in attachment_evidence
        ),
        100,
    )


# -----------------------------------------
# Глубокий анализ PDF-вложений
# -----------------------------------------

    pdf_attachment_analyses = (
        analyze_pdf_email_attachments(
            attachment_payloads
        )
    )


    pdf_attachment_score = max(
        (
            item.score
            for item
            in pdf_attachment_analyses
        ),
        default=0,
    )


# -----------------------------------------
# Итоговый компонент вложений
#
# Используем max, а не сумму:
# один PDF не должен дважды увеличивать
# риск за один и тот же объект.
# -----------------------------------------

    attachment_score = max(
        attachment_metadata_score,
        pdf_attachment_score,
    )

    # -----------------------------------------
    # 5. Общий риск
    # -----------------------------------------

    final_score = calculate_email_risk(
        header_score=header_score,
        text_score=text_score,
        url_score=url_score,
        attachment_score=(
            attachment_score
        ),
    )

    (
        risk_level,
        verdict,
        summary,
    ) = determine_email_verdict(
        final_score
    )

    eml_sha256 = (
        hashlib.sha256(
            raw_eml
        ).hexdigest()
    )

    return EmailAnalysisResult(
        analysis_id=None,

        eml_sha256=(
            eml_sha256
        ),

        subject=parsed.subject,

        from_addresses=(
            parsed.from_addresses
        ),

        to_addresses=(
            parsed.to_addresses
        ),

        cc_addresses=(
            parsed.cc_addresses
        ),

        reply_to_addresses=(
            parsed.reply_to_addresses
        ),

        return_path_addresses=(
            parsed.return_path_addresses
        ),

        message_id=(
            parsed.message_id
        ),

        date_header=(
            parsed.date_header
        ),

        authentication=(
            parsed.authentication
        ),

        received_header_count=(
            parsed.received_header_count
        ),

        header_score=(
            header_score
        ),

        text_score=(
            text_score
        ),

        url_score=(
            url_score
        ),

        attachment_score=(
            attachment_score
        ),

        score=(
            final_score
        ),

        risk_level=(
            risk_level
        ),

        verdict=(
            verdict
        ),

        summary=(
            summary
        ),

        header_evidence=(
            header_evidence
        ),

        attachment_evidence=(
            attachment_evidence
        ),

        text_analysis=(
            text_analysis
        ),

        urls=urls,

        has_urls=bool(
            urls
        ),

        url_count=len(
            urls
        ),

        attachments=(
            parsed.attachments
        ),

        attachment_count=(
            parsed.attachment_count
        ),
        pdf_attachment_analyses=(
            pdf_attachment_analyses
        ),

        pdf_attachment_count=len(
        pdf_attachment_analyses
        ),

        analyzer_version=(
            "email-header-text-url-2.0"
        ),
    )