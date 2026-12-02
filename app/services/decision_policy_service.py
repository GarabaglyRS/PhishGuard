from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


SecurityDecision = Literal[
    "allowed",
    "soc_review",
    "action_required",
]


DeepDecision = Literal[
    "not_phishing",
    "uncertain",
    "phishing",
]


@dataclass(
    frozen=True
)
class DecisionPolicyResult:
    """
    Итог Decision Policy для
    автоматического Security Event.

    Decision Policy не изменяет:
    - Routing Score;
    - Fast score;
    - Deep score.

    Она только определяет,
    что делать с уже полученными
    аналитическими результатами.
    """

    decision: SecurityDecision | None

    reasons: list[
        dict[str, Any]
    ]


def evaluate_decision_policy(
    *,
    fast_scores: list[int],
    decisive_fast_signal: bool = False,

    deep_triggered: bool = False,
    deep_status: str | None = None,
    deep_decision: str | None = None,

    processing_failed: bool = False,
) -> DecisionPolicyResult:
    """
    Формирует итоговое решение
    для автоматического события.

    Основные правила:

    1. Техническая ошибка
       не считается phishing HIGH.
       Событие отправляется в SOC Review.

    2. Сильный независимый Fast-сигнал
       сразу требует реагирования.

       Например:
       - JavaScript;
       - Launch;
       - structural >= 60;
       - URL >= 60;
       - другой подтверждённый
         decisive signal.

    3. Если Auto Deep запущен,
       Decision Policy ждёт его результат.

    4. Deep phishing
       -> action_required.

    5. Deep uncertain
       -> soc_review.

    6. Deep not_phishing
       не отменяет автоматически
       MEDIUM/HIGH Fast.

       При конфликте:
       -> soc_review.

    7. Без Deep:
       LOW    -> allowed
       MEDIUM -> soc_review
       HIGH   -> action_required
    """

    # -------------------------------------------------
    # 1. Техническая ошибка
    # -------------------------------------------------

    if processing_failed:

        return DecisionPolicyResult(
            decision="soc_review",

            reasons=[
                {
                    "code": "processing_error",

                    "title": (
                        "Автоматическая обработка "
                        "завершилась технической ошибкой"
                    ),
                }
            ],
        )

    # -------------------------------------------------
    # 2. Подготавливаем Fast risk
    # -------------------------------------------------

    prepared_scores = [
        max(
            0,
            min(
                int(score),
                100,
            ),
        )
        for score
        in fast_scores
        if score is not None
    ]

    if not prepared_scores:

        return DecisionPolicyResult(
            decision=None,

            reasons=[
                {
                    "code": "fast_result_missing",

                    "title": (
                        "Итоговый Fast-результат "
                        "ещё не получен"
                    ),
                }
            ],
        )

    strongest_fast_score = max(
        prepared_scores
    )

    # -------------------------------------------------
    # 3. Решающий независимый Fast-сигнал
    #
    # Такой сигнал не должен ждать Deep.
    # -------------------------------------------------

    if decisive_fast_signal:

        return DecisionPolicyResult(
            decision="action_required",

            reasons=[
                {
                    "code": (
                        "decisive_fast_signal"
                    ),

                    "title": (
                        "Обнаружен сильный "
                        "независимый признак угрозы"
                    ),
                }
            ],
        )

    # -------------------------------------------------
    # 4. Auto Deep был запущен
    # -------------------------------------------------

    if deep_triggered:

        normalized_status = str(
            deep_status
            or ""
        ).lower()

        normalized_deep_decision = str(
            deep_decision
            or ""
        ).lower()

        # Deep ещё выполняется.
        if normalized_status in {
            "",
            "queued",
            "running",
        }:

            return DecisionPolicyResult(
                decision=None,

                reasons=[
                    {
                        "code": "deep_pending",

                        "title": (
                            "Итоговое решение ожидает "
                            "завершения Deep Analysis"
                        ),
                    }
                ],
            )

        # Ошибка Deep не является
        # доказательством phishing.
        if normalized_status == "failed":

            return DecisionPolicyResult(
                decision="soc_review",

                reasons=[
                    {
                        "code": "deep_failed",

                        "title": (
                            "Deep Analysis завершился "
                            "технической ошибкой"
                        ),
                    }
                ],
            )

        if normalized_status == "completed":

            # -----------------------------------------
            # Deep подтвердил phishing
            # -----------------------------------------

            if (
                normalized_deep_decision
                == "phishing"
            ):

                return DecisionPolicyResult(
                    decision="action_required",

                    reasons=[
                        {
                            "code": (
                                "deep_phishing"
                            ),

                            "title": (
                                "Deep Analysis подтвердил "
                                "фишинговые признаки"
                            ),
                        }
                    ],
                )

            # -----------------------------------------
            # Deep не смог дать уверенный ответ
            # -----------------------------------------

            if (
                normalized_deep_decision
                == "uncertain"
            ):

                return DecisionPolicyResult(
                    decision="soc_review",

                    reasons=[
                        {
                            "code": (
                                "deep_uncertain"
                            ),

                            "title": (
                                "Deep Analysis дал "
                                "неопределённый результат"
                            ),
                        }
                    ],
                )

            # -----------------------------------------
            # Deep = not_phishing
            #
            # Он не должен автоматически
            # отменять MEDIUM/HIGH Fast.
            # -----------------------------------------

            if (
                normalized_deep_decision
                == "not_phishing"
            ):

                if strongest_fast_score >= 25:

                    return DecisionPolicyResult(
                        decision="soc_review",

                        reasons=[
                            {
                                "code": (
                                    "fast_deep_conflict"
                                ),

                                "title": (
                                    "Fast и Deep Analysis "
                                    "дают разные результаты"
                                ),
                            }
                        ],
                    )

                return DecisionPolicyResult(
                    decision="allowed",

                    reasons=[
                        {
                            "code": (
                                "low_fast_deep_not_phishing"
                            ),

                            "title": (
                                "Fast-риск низкий, "
                                "Deep не подтвердил "
                                "фишинговые признаки"
                            ),
                        }
                    ],
                )

        # Неизвестное техническое состояние.
        return DecisionPolicyResult(
            decision="soc_review",

            reasons=[
                {
                    "code": (
                        "deep_result_incomplete"
                    ),

                    "title": (
                        "Результат Deep Analysis "
                        "нельзя однозначно обработать"
                    ),
                }
            ],
        )

    # -------------------------------------------------
    # 5. Deep не запускался
    # -------------------------------------------------

    if strongest_fast_score >= 60:

        return DecisionPolicyResult(
            decision="action_required",

            reasons=[
                {
                    "code": "high_fast_risk",

                    "title": (
                        "Fast-анализ выявил "
                        "высокий уровень риска"
                    ),
                }
            ],
        )

    if strongest_fast_score >= 25:

        return DecisionPolicyResult(
            decision="soc_review",

            reasons=[
                {
                    "code": "medium_fast_risk",

                    "title": (
                        "Fast-анализ дал "
                        "неоднозначный уровень риска"
                    ),
                }
            ],
        )

    return DecisionPolicyResult(
        decision="allowed",

        reasons=[
            {
                "code": "low_fast_risk",

                "title": (
                    "Fast-анализ не выявил "
                    "значимых признаков угрозы"
                ),
            }
        ],
    )