from __future__ import annotations

import re

from dataclasses import (
    dataclass,
)
from typing import Literal

from sqlalchemy.orm import Session

from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    NormalizedMessengerEvent,
)


ROUTING_FULL_ANALYSIS_THRESHOLD = 30


URL_PATTERN = re.compile(
    r"(?i)\b(?:https?://|www\.)"
    r"[^\s<>()\[\]{}]+"
)


CREDENTIAL_PATTERNS = (
    re.compile(
        r"(?i)парол"
    ),
    re.compile(
        r"(?i)логин"
    ),
    re.compile(
        r"(?i)уч[её]тн\w*\s+запис"
    ),
    re.compile(
        r"(?i)код\s+подтверж"
    ),
    re.compile(
        r"(?i)код\s+из\s+(?:смс|sms)"
    ),
    re.compile(
        r"(?i)\botp\b"
    ),
    re.compile(
        r"(?i)\bpassword\b"
    ),
    re.compile(
        r"(?i)\bcredentials?\b"
    ),
    re.compile(
        r"(?i)\blogin\b"
    ),
    re.compile(
        r"(?i)\bsign[\s-]?in\b"
    ),
    re.compile(
        r"(?i)\bverify\s+account\b"
    ),
)


URGENCY_PATTERNS = (
    re.compile(
        r"(?i)срочн"
    ),
    re.compile(
        r"(?i)немедлен"
    ),
    re.compile(
        r"(?i)как\s+можно\s+скорее"
    ),
    re.compile(
        r"(?i)заблокир"
    ),
    re.compile(
        r"(?i)приостанов"
    ),
    re.compile(
        r"(?i)последн\w*\s+предупреж"
    ),
    re.compile(
        r"(?i)\burgent\b"
    ),
    re.compile(
        r"(?i)\bimmediately\b"
    ),
    re.compile(
        r"(?i)\bsuspend"
    ),
    re.compile(
        r"(?i)\bblocked\b"
    ),
)


FINANCIAL_PATTERNS = (
    re.compile(
        r"(?i)перевод"
    ),
    re.compile(
        r"(?i)оплат"
    ),
    re.compile(
        r"(?i)сч[её]т"
    ),
    re.compile(
        r"(?i)реквизит"
    ),
    re.compile(
        r"(?i)банковск"
    ),
    re.compile(
        r"(?i)карт"
    ),
    re.compile(
        r"(?i)\binvoice\b"
    ),
    re.compile(
        r"(?i)\bpayment\b"
    ),
    re.compile(
        r"(?i)\bbank\b"
    ),
)


@dataclass(
    frozen=True
)
class RoutingReason:
    """
    Один прозрачный признак,
    повлиявший на маршрутизацию.

    matched text намеренно
    не сохраняется.
    """

    code: str

    category: str

    title: str

    score: int


@dataclass(
    frozen=True
)
class MessengerRoutingResult:
    """
    Результат дешёвой маршрутизации.

    score НЕ является phishing risk.
    """

    score: int

    routing_status: Literal[
        "filtered",
        "analysis_required",
    ]

    requires_full_analysis: bool

    reasons: tuple[
        RoutingReason,
        ...,
    ]


@dataclass(
    frozen=True
)
class MessengerRoutingApplyResult:
    """
    Результат применения Routing
    к SecurityEvent.

    evaluated=False означает,
    что событие уже было
    маршрутизировано ранее.
    """

    result: MessengerRoutingResult

    evaluated: bool


def _matches_any(
    *,
    text: str,
    patterns: tuple[
        re.Pattern[str],
        ...,
    ],
) -> bool:
    return any(
        pattern.search(
            text
        )
        is not None
        for pattern
        in patterns
    )


def _build_reason(
    *,
    code: str,
    category: str,
    title: str,
    score: int,
) -> RoutingReason:
    return RoutingReason(
        code=code,
        category=category,
        title=title,
        score=score,
    )


def evaluate_messenger_routing(
    event: NormalizedMessengerEvent,
) -> MessengerRoutingResult:
    """
    Выполняет дешёвую маршрутизацию
    корпоративного сообщения.

    На данном этапе НЕ используются:

    - mDeBERTa;
    - MiniLM;
    - URL ML;
    - Threat Intelligence;
    - итоговый Risk Engine.

    Цель функции только одна:

        определить необходимость
        полного анализа сообщения.

    Пороговые веса являются
    инженерной начальной версией
    и должны быть проверены
    на этапе VAL-1.
    """

    reasons: list[
        RoutingReason
    ] = []

    text = (
        event.payload.text
        or ""
    )

    previous_count = (
        event.context
        .previous_interaction_count
    )

    days_since_last = (
        event.context
        .days_since_last_interaction
    )

    # Первый контакт.
    if previous_count == 0:

        reasons.append(
            _build_reason(
                code="first_contact",
                category="context",
                title=(
                    "Первое взаимодействие "
                    "с отправителем"
                ),
                score=30,
            )
        )

    # Внешний пользователь.
    if (
        event.sender.is_external
        is True
    ):

        reasons.append(
            _build_reason(
                code="external_sender",
                category="context",
                title=(
                    "Сообщение от внешнего "
                    "отправителя"
                ),
                score=30,
            )
        )

    # Длительный перерыв.
    #
    # Для первого контакта этот сигнал
    # отдельно не добавляем.
    if (
        previous_count is not None
        and previous_count > 0
        and days_since_last is not None
    ):

        if days_since_last >= 90:

            reasons.append(
                _build_reason(
                    code=(
                        "long_interaction_gap"
                    ),
                    category="context",
                    title=(
                        "Длительный перерыв "
                        "во взаимодействии"
                    ),
                    score=15,
                )
            )

        elif days_since_last >= 30:

            reasons.append(
                _build_reason(
                    code=(
                        "interaction_gap"
                    ),
                    category="context",
                    title=(
                        "Значительный перерыв "
                        "во взаимодействии"
                    ),
                    score=10,
                )
            )

    # URL.
    if URL_PATTERN.search(
        text
    ) is not None:

        reasons.append(
            _build_reason(
                code="contains_url",
                category="content",
                title=(
                    "Сообщение содержит URL"
                ),
                score=30,
            )
        )

    # Вложения.
    if event.artifacts:

        reasons.append(
            _build_reason(
                code="has_attachment",
                category="content",
                title=(
                    "Сообщение содержит "
                    "вложение"
                ),
                score=30,
            )
        )

    # Запрос аутентификационных данных.
    if _matches_any(
        text=text,
        patterns=(
            CREDENTIAL_PATTERNS
        ),
    ):

        reasons.append(
            _build_reason(
                code="credential_request",
                category=(
                    "social_engineering"
                ),
                title=(
                    "Обнаружены признаки "
                    "запроса аутентификационных "
                    "данных"
                ),
                score=30,
            )
        )

    # Срочность / угроза.
    if _matches_any(
        text=text,
        patterns=(
            URGENCY_PATTERNS
        ),
    ):

        reasons.append(
            _build_reason(
                code="urgency_or_threat",
                category=(
                    "social_engineering"
                ),
                title=(
                    "Обнаружены признаки "
                    "срочности или угрозы"
                ),
                score=15,
            )
        )

    # Финансовый контекст.
    if _matches_any(
        text=text,
        patterns=(
            FINANCIAL_PATTERNS
        ),
    ):

        reasons.append(
            _build_reason(
                code="financial_context",
                category=(
                    "social_engineering"
                ),
                title=(
                    "Обнаружен финансовый "
                    "контекст"
                ),
                score=15,
            )
        )

    raw_score = sum(
        reason.score
        for reason
        in reasons
    )

    score = min(
        raw_score,
        100,
    )

    requires_full_analysis = (
        score
        >= ROUTING_FULL_ANALYSIS_THRESHOLD
    )

    routing_status: Literal[
        "filtered",
        "analysis_required",
    ]

    if requires_full_analysis:
        routing_status = (
            "analysis_required"
        )
    else:
        routing_status = (
            "filtered"
        )

    return MessengerRoutingResult(
        score=score,
        routing_status=(
            routing_status
        ),
        requires_full_analysis=(
            requires_full_analysis
        ),
        reasons=tuple(
            reasons
        ),
    )


def _serialize_reasons(
    reasons: tuple[
        RoutingReason,
        ...,
    ],
) -> list[dict]:
    """
    Формирует privacy-safe
    представление причин Routing.

    Исходный текст и совпавшие
    фрагменты не сохраняются.
    """

    return [
        {
            "code": reason.code,
            "category": (
                reason.category
            ),
            "title": reason.title,
            "score": reason.score,
        }
        for reason
        in reasons
    ]


def _result_from_record(
    record: SecurityEventRecord,
) -> MessengerRoutingResult:
    """
    Восстанавливает уже сохранённый
    Routing Result при повторной
    доставке event_id.
    """

    stored_reasons = tuple(
        RoutingReason(
            code=str(
                item.get(
                    "code",
                    "",
                )
            ),
            category=str(
                item.get(
                    "category",
                    "",
                )
            ),
            title=str(
                item.get(
                    "title",
                    "",
                )
            ),
            score=int(
                item.get(
                    "score",
                    0,
                )
            ),
        )
        for item
        in (
            record.routing_reasons
            or []
        )
    )

    routing_status = (
        record.routing_status
    )

    requires_full_analysis = (
        routing_status
        == "analysis_required"
    )

    return MessengerRoutingResult(
        score=(
            record.routing_risk_score
            or 0
        ),
        routing_status=(
            routing_status
        ),
        requires_full_analysis=(
            requires_full_analysis
        ),
        reasons=stored_reasons,
    )


def apply_messenger_routing(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    event: NormalizedMessengerEvent,
) -> MessengerRoutingApplyResult:
    """
    Идемпотентно применяет Routing
    к автоматическому Messenger Event.

    Повторная доставка того же event_id
    не должна повторно изменять уже
    рассчитанный результат.
    """

    if (
        security_event.channel
        != "corporate_messenger"
    ):
        raise ValueError(
            "SecurityEvent не является "
            "событием корпоративного "
            "мессенджера."
        )

    if (
        security_event.event_id
        != str(
            event.event_id
        )
    ):
        raise ValueError(
            "event_id не соответствует "
            "SecurityEventRecord."
        )

    if (
        security_event.routing_status
        != "not_evaluated"
    ):
        return (
            MessengerRoutingApplyResult(
                result=(
                    _result_from_record(
                        security_event
                    )
                ),
                evaluated=False,
            )
        )

    result = (
        evaluate_messenger_routing(
            event
        )
    )

    security_event.routing_status = (
        result.routing_status
    )

    security_event.routing_risk_score = (
        result.score
    )

    security_event.routing_reasons = (
        _serialize_reasons(
            result.reasons
        )
    )

    security_event.processing_status = (
        "routed"
    )

    security_event.error_message = None

    database.commit()

    database.refresh(
        security_event
    )

    return MessengerRoutingApplyResult(
        result=result,
        evaluated=True,
    )