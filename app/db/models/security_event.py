from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.db.base import Base
from app.db.models.analysis import (
    create_analysis_id,
    utc_now,
)


class SecurityEventRecord(Base):
    """
    Автоматически поступившее
    событие безопасности.

    SecurityEventRecord относится
    к автоматическому контуру:

        Collection Module
            ->
        Intake API
            ->
        Security Event
            ->
        Routing / Analysis
            ->
        Decision / SOC

    Ручные проверки сотрудников
    продолжают храниться отдельно
    через AnalysisJobRecord.

    Исходный текст сообщения,
    EML, содержимое вложений,
    полные email-адреса и другие
    конфиденциальные payload-данные
    в этой таблице не сохраняются.
    """

    __tablename__ = "security_events"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=create_analysis_id,
    )

    # Идентификатор события,
    # сформированный Collection Module.
    #
    # Повторная отправка одного event_id
    # не должна создавать новое событие.
    event_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        unique=True,
        index=True,
    )

    schema_version: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="1.0",
    )

    channel: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        index=True,
    )

    source_system: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="message",
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    # Безопасные общие сведения
    # об участниках и артефактах.
    sender_is_external: Mapped[
        bool | None
    ] = mapped_column(
        Boolean,
        nullable=True,
    )

    recipient_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    artifact_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Контекст корпоративного мессенджера.
    #
    # Эти поля являются входом будущего
    # Routing Service, но сами по себе
    # не являются phishing verdict.
    messenger_previous_interaction_count: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    messenger_days_since_last_interaction: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    messenger_is_group_chat: Mapped[
        bool | None
    ] = mapped_column(
        Boolean,
        nullable=True,
    )

    # Жизненный цикл автоматического события.
    processing_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="received",
        index=True,
    )

    # Состояние предварительной маршрутизации.
    #
    # Для Email Routing может быть
    # неприменим, поскольку Email
    # анализируется полностью.
    routing_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="not_evaluated",
        index=True,
    )

    # routing_risk_score НЕ является
    # итоговым риском фишинга.
    #
    # Он отвечает только на вопрос:
    # нужно ли отправлять Messenger Event
    # на полный тяжёлый анализ.
    routing_risk_score: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    routing_reasons: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Основное задание анализа,
    # которое позднее будет создано
    # автоматическим pipeline.
    #
    # На ARCH-3A оно ещё отсутствует.
    primary_analysis_job_id: Mapped[
        str | None
    ] = mapped_column(
        String(36),
        ForeignKey(
            "analysis_jobs.id"
        ),
        nullable=True,
        index=True,
    )

    # Результат Fast-анализа.
    #
    # Пока остаётся NULL.
    fast_risk_score: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    fast_risk_level: Mapped[
        str | None
    ] = mapped_column(
        String(20),
        nullable=True,
        index=True,
    )

    # Автоматический Deep.
    #
    # На данном этапе только готовим
    # место под будущую политику.
    deep_triggered: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    deep_trigger_reasons: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Итоговая политика обработки.
    #
    # Позже здесь будут, например:
    #
    # allowed
    # soc_review
    # action_required
    decision: Mapped[
        str | None
    ] = mapped_column(
        String(30),
        nullable=True,
        index=True,
    )

    decision_reasons: Mapped[
        list[dict[str, Any]]
    ] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    # Техническая ошибка не является
    # признаком высокого риска.
    error_message: Mapped[
        str | None
    ] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    evaluated_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )