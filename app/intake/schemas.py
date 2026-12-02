from __future__ import annotations

from datetime import datetime
from typing import (
    Annotated,
    Literal,
)

from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
    model_validator,
)


SCHEMA_VERSION = "1.0"


class StrictModel(
    BaseModel
):
    """
    Базовая схема входных событий.

    Неизвестные поля запрещены намеренно.

    Таким образом модуль сбора
    не может незаметно передавать
    в модуль анализа собственные
    оценки риска или неоговорённые
    аналитические признаки.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class EventParty(
    StrictModel
):
    """
    Участник коммуникации.

    Для почты обычно используется address.
    Для корпоративного мессенджера —
    внутренний идентификатор id.

    Допускается наличие обоих значений.
    """

    id: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    address: str | None = Field(
        default=None,
        min_length=1,
        max_length=320,
    )

    display_name: str | None = Field(
        default=None,
        max_length=200,
    )

    is_external: bool | None = None

    @model_validator(
        mode="after"
    )
    def require_identity(
        self,
    ) -> EventParty:
        """
        У участника должен быть
        хотя бы один устойчивый
        идентификатор.
        """

        if (
            self.id is None
            and self.address is None
        ):
            raise ValueError(
                "У участника должен быть "
                "указан id или address."
            )

        return self


class ArtifactReference(
    StrictModel
):
    """
    Ссылка на связанный артефакт.

    Содержимое файла непосредственно
    в NormalizedEvent не помещается.

    ref является непрозрачной ссылкой,
    которую позднее будет разрешать
    отдельный слой хранения артефактов.
    """

    artifact_id: UUID

    type: Literal[
        "eml",
        "pdf",
        "docx",
        "xlsx",
        "other",
    ]

    ref: str = Field(
        min_length=1,
        max_length=500,
    )

    filename: str | None = Field(
        default=None,
        max_length=255,
    )

    content_type: str | None = Field(
        default=None,
        max_length=200,
    )

    sha256: str | None = Field(
        default=None,
        pattern=(
            r"^[0-9a-fA-F]{64}$"
        ),
    )

    size_bytes: int | None = Field(
        default=None,
        ge=0,
    )


class EmailContext(
    StrictModel
):
    """
    Транспортный контекст
    почтового события.

    Здесь нет результатов
    security-анализа.
    """

    mailbox_id: str | None = Field(
        default=None,
        max_length=200,
    )


class MessengerContext(
    StrictModel
):
    """
    Контекст корпоративной переписки.

    previous_interaction_count и
    days_since_last_interaction —
    контекстные признаки маршрутизации,
    но не оценка фишинга.
    """

    conversation_id: str = Field(
        min_length=1,
        max_length=200,
    )

    previous_interaction_count: (
        int | None
    ) = Field(
        default=None,
        ge=0,
    )

    days_since_last_interaction: (
        int | None
    ) = Field(
        default=None,
        ge=0,
    )

    is_group_chat: bool = False


class EmailPayload(
    StrictModel
):
    """
    Email передаётся как исходный
    EML-артефакт.

    Заголовки, текст, URL и вложения
    извлекает уже Email Analyzer.
    """

    format: Literal[
        "eml"
    ] = "eml"


class MessengerPayload(
    StrictModel
):
    """
    Содержимое сообщения
    корпоративного мессенджера.

    URL из текста здесь отдельно
    не выделяются — это задача
    Analysis Module.
    """

    format: Literal[
        "text"
    ] = "text"

    text: str | None = Field(
        default=None,
        max_length=20_000,
    )

    @field_validator(
        "text"
    )
    @classmethod
    def normalize_text(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return None

        normalized = value.strip()

        return (
            normalized
            if normalized
            else None
        )


class NormalizedEventBase(
    StrictModel
):
    """
    Общая оболочка события,
    сформированного модулем сбора.
    """

    schema_version: Literal[
        "1.0"
    ] = SCHEMA_VERSION

    event_id: UUID

    source_system: str = Field(
        min_length=1,
        max_length=100,
    )

    event_type: Literal[
        "message"
    ] = "message"

    occurred_at: datetime

    sender: EventParty

    recipients: list[
        EventParty
    ] = Field(
        min_length=1,
        max_length=100,
    )

    artifacts: list[
        ArtifactReference
    ] = Field(
        default_factory=list,
        max_length=50,
    )

    @field_validator(
        "occurred_at"
    )
    @classmethod
    def require_timezone(
        cls,
        value: datetime,
    ) -> datetime:
        """
        В интеграционном контракте
        запрещаем naive datetime.

        Время события обязательно
        должно содержать часовой пояс.
        """

        if (
            value.tzinfo is None
            or value.utcoffset()
            is None
        ):
            raise ValueError(
                "occurred_at должен "
                "содержать часовой пояс."
            )

        return value


class NormalizedEmailEvent(
    NormalizedEventBase
):
    """
    Нормализованное событие
    электронной почты.

    Collection Module передаёт
    исходный EML как артефакт.

    Его security-oriented разбор
    выполняется уже Email Analyzer.
    """

    channel: Literal[
        "email"
    ]

    context: EmailContext = Field(
        default_factory=EmailContext
    )

    payload: EmailPayload = Field(
        default_factory=EmailPayload
    )

    @model_validator(
        mode="after"
    )
    def require_single_eml(
        self,
    ) -> NormalizedEmailEvent:
        """
        В первой версии автоматического
        Email-контура ровно один EML
        является исходным артефактом.

        Вложения отдельно передавать
        необязательно: их извлечёт
        существующий EML Parser.
        """

        eml_count = sum(
            artifact.type == "eml"
            for artifact
            in self.artifacts
        )

        if eml_count != 1:
            raise ValueError(
                "Email-событие должно "
                "содержать ровно один "
                "EML-артефакт."
            )

        return self


class NormalizedMessengerEvent(
    NormalizedEventBase
):
    """
    Нормализованное сообщение
    корпоративного мессенджера.
    """

    channel: Literal[
        "corporate_messenger"
    ]

    context: MessengerContext

    payload: MessengerPayload

    @model_validator(
        mode="after"
    )
    def require_message_content(
        self,
    ) -> NormalizedMessengerEvent:
        """
        Сообщение должно содержать
        текст либо хотя бы один
        связанный артефакт.
        """

        if (
            self.payload.text is None
            and not self.artifacts
        ):
            raise ValueError(
                "Messenger-событие должно "
                "содержать текст или хотя "
                "бы один артефакт."
            )

        return self


NormalizedEvent = Annotated[
    (
        NormalizedEmailEvent
        | NormalizedMessengerEvent
    ),
    Field(
        discriminator="channel"
    ),
]


normalized_event_adapter = (
    TypeAdapter(
        NormalizedEvent
    )
)


def parse_normalized_event(
    data: object,
) -> NormalizedEvent:
    """
    Единая точка валидации
    событий от Collection Module.

    На следующем этапе эту функцию
    будет использовать Intake API.
    """

    return (
        normalized_event_adapter
        .validate_python(
            data
        )
    )