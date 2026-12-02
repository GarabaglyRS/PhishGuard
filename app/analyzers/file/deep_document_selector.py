from __future__ import annotations

import re

from dataclasses import dataclass


DEEP_FRAGMENT_SIZE = 1200

MAX_DEEP_FRAGMENTS = 6

MAX_URL_CONTEXT_FRAGMENTS = 1

MAX_SUSPICIOUS_CONTEXT_FRAGMENTS = 2

CONTEXT_OVERLAP_THRESHOLD = 0.35

GENERAL_OVERLAP_THRESHOLD = 0.65


HTTP_URL_PATTERN = re.compile(
    r"https?://[^\s<>\"'\]\[()]+",
    flags=re.IGNORECASE,
)


SUSPICIOUS_TEXT_PATTERN = re.compile(
    (
        r"\b("
        r"urgent|urgently|immediately|"
        r"verify|verification|"
        r"password|credential|credentials|"
        r"login|sign[\s-]?in|"
        r"account|suspend|suspended|blocked|"
        r"payment|invoice|transfer|bank|"
        r"gift|reward|prize|"
        r"security|confirm|confirmation|"
        r"secret|confidential|"
        r"click|open|download|install|"
        r"срочно|немедленно|"
        r"подтверд|провер|"
        r"парол|учетн|учётн|"
        r"войти|вход|"
        r"аккаунт|учетная запись|учётная запись|"
        r"заблок|приостанов|"
        r"платеж|платёж|перевод|банк|"
        r"подарок|выигрыш|вознагражден|"
        r"безопасност|"
        r"секрет|конфиденциал|"
        r"нажмите|перейдите|"
        r"откройте|скачайте|установите"
        r")\b"
    ),
    flags=re.IGNORECASE,
)


SOURCE_PRIORITY = {
    "representative": 0,
    "url_context": 1,
    "suspicious_context": 2,
}


@dataclass(frozen=True)
class DeepDocumentFragment:
    """
    Внутренний выбранный фрагмент.

    text существует только во время
    анализа и не должен сохраняться.
    """

    text: str

    start: int

    end: int

    source: str

    position_label: str


@dataclass(frozen=True)
class DeepFragmentSelection:
    """
    Итог выбора фрагментов Deep Analysis.
    """

    fragments: tuple[
        DeepDocumentFragment,
        ...
    ]

    candidate_count: int

    selection_limited: bool

    original_text_length: int


def normalize_document_text(
    text: str,
) -> str:
    """
    Минимально нормализует пробельные символы.
    """

    prepared = (
        text
        or ""
    )

    prepared = prepared.replace(
        "\x00",
        " ",
    )

    prepared = re.sub(
        r"[ \t]+",
        " ",
        prepared,
    )

    prepared = re.sub(
        r"\n{3,}",
        "\n\n",
        prepared,
    )

    return prepared.strip()


def mask_urls_for_text_matching(
    text: str,
) -> str:
    """
    Маскирует URL пробелами,
    сохраняя длину строки.

    Благодаря этому слова вроде:

    /login
    /verify
    /payment

    внутри URL не считаются
    suspicious-text признаками.
    """

    if not text:
        return text

    characters = list(
        text
    )

    for match in (
        HTTP_URL_PATTERN
        .finditer(
            text
        )
    ):
        for index in range(
            match.start(),
            match.end(),
        ):
            characters[
                index
            ] = " "

    return "".join(
        characters
    )


def clamp_fragment_start(
    *,
    text_length: int,
    desired_start: int,
) -> int:

    if (
        text_length
        <= DEEP_FRAGMENT_SIZE
    ):
        return 0

    maximum_start = (
        text_length
        - DEEP_FRAGMENT_SIZE
    )

    return max(
        0,
        min(
            desired_start,
            maximum_start,
        ),
    )


def build_fragment(
    *,
    text: str,
    desired_start: int,
    source: str,
    position_label: str,
) -> DeepDocumentFragment:

    start = clamp_fragment_start(
        text_length=len(
            text
        ),

        desired_start=(
            desired_start
        ),
    )

    end = min(
        start
        + DEEP_FRAGMENT_SIZE,
        len(
            text
        ),
    )

    return DeepDocumentFragment(
        text=text[
            start:end
        ].strip(),

        start=start,

        end=end,

        source=source,

        position_label=(
            position_label
        ),
    )


def calculate_overlap_ratio(
    first: DeepDocumentFragment,
    second: DeepDocumentFragment,
) -> float:
    """
    Возвращает долю перекрытия
    относительно меньшего фрагмента.
    """

    overlap_start = max(
        first.start,
        second.start,
    )

    overlap_end = min(
        first.end,
        second.end,
    )

    overlap = max(
        0,
        overlap_end
        - overlap_start,
    )

    shorter_length = min(
        first.end
        - first.start,

        second.end
        - second.start,
    )

    if shorter_length <= 0:
        return 0.0

    return (
        overlap
        / shorter_length
    )


def fragments_overlap_too_much(
    first: DeepDocumentFragment,
    second: DeepDocumentFragment,
) -> bool:

    return (
        calculate_overlap_ratio(
            first,
            second,
        )
        >= GENERAL_OVERLAP_THRESHOLD
    )


def get_source_priority(
    source: str,
) -> int:

    return SOURCE_PRIORITY.get(
        source,
        0,
    )


def add_or_promote_fragment(
    selected: list[
        DeepDocumentFragment
    ],
    candidate: DeepDocumentFragment,
) -> bool:
    """
    Не отправляет почти одинаковые
    участки в mDeBERTa дважды.

    Если contextual fragment совпадает
    с representative, сохраняется
    более информативный source.
    """

    if not candidate.text:
        return False

    candidate_priority = (
        get_source_priority(
            candidate.source
        )
    )

    for index, existing in enumerate(
        selected
    ):

        if not fragments_overlap_too_much(
            existing,
            candidate,
        ):
            continue

        existing_priority = (
            get_source_priority(
                existing.source
            )
        )

        if (
            candidate_priority
            > existing_priority
        ):
            selected[
                index
            ] = candidate

            return True

        return False

    if (
        len(
            selected
        )
        >= MAX_DEEP_FRAGMENTS
    ):
        return False

    selected.append(
        candidate
    )

    return True


def build_context_candidates(
    text: str,
) -> list[
    DeepDocumentFragment
]:
    """
    Формирует все исходные contextual
    кандидаты до кластеризации.
    """

    candidates: list[
        DeepDocumentFragment
    ] = []

    half_window = (
        DEEP_FRAGMENT_SIZE
        // 2
    )

    for match in (
        HTTP_URL_PATTERN
        .finditer(
            text
        )
    ):
        candidates.append(
            build_fragment(
                text=text,

                desired_start=(
                    match.start()
                    - half_window
                ),

                source=(
                    "url_context"
                ),

                position_label=(
                    "Контекст URL"
                ),
            )
        )

    text_without_urls = (
        mask_urls_for_text_matching(
            text
        )
    )

    for match in (
        SUSPICIOUS_TEXT_PATTERN
        .finditer(
            text_without_urls
        )
    ):
        candidates.append(
            build_fragment(
                text=text,

                desired_start=(
                    match.start()
                    - half_window
                ),

                source=(
                    "suspicious_context"
                ),

                position_label=(
                    "Подозрительный контекст"
                ),
            )
        )

    return candidates


def calculate_context_candidate_score(
    candidate: DeepDocumentFragment,
) -> int:
    """
    Приблизительно оценивает,
    насколько насыщен contextual region.

    Это НЕ risk score.

    Значение используется только
    для выбора ограниченного числа
    фрагментов для mDeBERTa.
    """

    if (
        candidate.source
        == "url_context"
    ):
        return len(
            list(
                HTTP_URL_PATTERN.finditer(
                    candidate.text
                )
            )
        )

    if (
        candidate.source
        == "suspicious_context"
    ):
        text_without_urls = (
            mask_urls_for_text_matching(
                candidate.text
            )
        )

        return len(
            list(
                SUSPICIOUS_TEXT_PATTERN
                .finditer(
                    text_without_urls
                )
            )
        )

    return 0


def select_best_context_candidates(
    candidates: list[
        DeepDocumentFragment
    ],
    *,
    source: str,
    maximum_count: int,
) -> list[
    DeepDocumentFragment
]:
    """
    Кластеризует близкие contextual regions.

    Например, четыре suspicious matches,
    находящиеся почти подряд,
    больше не приводят автоматически
    к четырём вызовам mDeBERTa.

    Выбираются наиболее насыщенные
    неперекрывающиеся области.
    """

    matching = [
        candidate
        for candidate
        in candidates
        if candidate.source
        == source
    ]

    ranked = sorted(
        matching,
        key=lambda candidate: (
            -calculate_context_candidate_score(
                candidate
            ),
            candidate.start,
        ),
    )

    selected: list[
        DeepDocumentFragment
    ] = []

    for candidate in ranked:

        if (
            len(
                selected
            )
            >= maximum_count
        ):
            break

        duplicate_region = any(
            calculate_overlap_ratio(
                candidate,
                existing,
            )
            >= CONTEXT_OVERLAP_THRESHOLD

            for existing
            in selected
        )

        if duplicate_region:
            continue

        selected.append(
            candidate
        )

    return sorted(
        selected,
        key=lambda candidate: (
            candidate.start
        ),
    )


def build_representative_fragments(
    text: str,
) -> list[
    DeepDocumentFragment
]:

    text_length = len(
        text
    )

    if (
        text_length
        <= DEEP_FRAGMENT_SIZE
    ):
        return [
            build_fragment(
                text=text,

                desired_start=0,

                source=(
                    "representative"
                ),

                position_label=(
                    "Весь документ"
                ),
            )
        ]

    middle_start = (
        text_length
        // 2
        - DEEP_FRAGMENT_SIZE
        // 2
    )

    end_start = (
        text_length
        - DEEP_FRAGMENT_SIZE
    )

    return [
        build_fragment(
            text=text,

            desired_start=0,

            source=(
                "representative"
            ),

            position_label=(
                "Начало"
            ),
        ),

        build_fragment(
            text=text,

            desired_start=(
                middle_start
            ),

            source=(
                "representative"
            ),

            position_label=(
                "Середина"
            ),
        ),

        build_fragment(
            text=text,

            desired_start=(
                end_start
            ),

            source=(
                "representative"
            ),

            position_label=(
                "Конец"
            ),
        ),
    ]


def select_deep_document_fragments(
    text: str,
) -> DeepFragmentSelection:
    """
    Выбирает ограниченное количество
    информативных Deep-фрагментов.

    Максимальная схема:

    - начало;
    - середина;
    - конец;
    - до 1 URL region;
    - до 2 suspicious regions.

    Перекрывающиеся regions
    предварительно кластеризуются.

    Исходный текст существует
    только во время анализа.
    """

    prepared = (
        normalize_document_text(
            text
        )
    )

    if not prepared:
        return DeepFragmentSelection(
            fragments=tuple(),

            candidate_count=0,

            selection_limited=False,

            original_text_length=0,
        )

    representative = (
        build_representative_fragments(
            prepared
        )
    )

    raw_context_candidates = (
        build_context_candidates(
            prepared
        )
    )

    best_url_candidates = (
        select_best_context_candidates(
            raw_context_candidates,

            source="url_context",

            maximum_count=(
                MAX_URL_CONTEXT_FRAGMENTS
            ),
        )
    )

    best_suspicious_candidates = (
        select_best_context_candidates(
            raw_context_candidates,

            source=(
                "suspicious_context"
            ),

            maximum_count=(
                MAX_SUSPICIOUS_CONTEXT_FRAGMENTS
            ),
        )
    )

    candidate_count = (
        len(
            representative
        )
        + len(
            raw_context_candidates
        )
    )

    selected: list[
        DeepDocumentFragment
    ] = []

    for candidate in representative:
        add_or_promote_fragment(
            selected,
            candidate,
        )

    for candidate in (
        best_url_candidates
    ):
        add_or_promote_fragment(
            selected,
            candidate,
        )

    for candidate in (
        best_suspicious_candidates
    ):
        add_or_promote_fragment(
            selected,
            candidate,
        )

    selected = selected[
        :MAX_DEEP_FRAGMENTS
    ]

    selection_limited = (
        candidate_count
        > len(
            selected
        )
    )

    return DeepFragmentSelection(
        fragments=tuple(
            selected
        ),

        candidate_count=(
            candidate_count
        ),

        selection_limited=(
            selection_limited
        ),

        original_text_length=len(
            prepared
        ),
    )