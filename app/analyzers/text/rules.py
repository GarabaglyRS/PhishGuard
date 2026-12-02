from __future__ import annotations

import re
import unicodedata

from dataclasses import dataclass
from typing import Literal

from app.analyzers.text.schemas import (
    TextEvidence,
)


TextCategory = Literal[
    "urgency",
    "threat",
    "authority",
    "secrecy",
    "credentials",
    "financial",
    "reward",
    "action",
]


Severity = Literal[
    "low",
    "medium",
    "high",
]


@dataclass(frozen=True)
class TextRule:
    """
    Одно правило текстового анализатора.
    """

    code: str
    category: TextCategory

    title: str
    description: str

    score: int
    severity: Severity

    patterns: tuple[str, ...]


CATEGORY_SCORE_CAPS: dict[
    TextCategory,
    int,
] = {
    "urgency": 20,
    "threat": 25,
    "authority": 15,
    "secrecy": 15,
    "credentials": 40,
    "financial": 30,
    "reward": 15,
    "action": 25,
}


TEXT_RULES: tuple[TextRule, ...] = (
    TextRule(
        code="TEXT_URGENCY_IMMEDIATE",
        category="urgency",
        title="Создание искусственной срочности",
        description=(
            "Сообщение требует выполнить действие "
            "немедленно или без дополнительной проверки."
        ),
        score=15,
        severity="medium",
        patterns=(
            r"\bсрочн\w*\b",
            r"\bнемедленн\w*\b",
            r"\bпрямо\s+сейчас\b",
            r"\bбез\s+промедления\b",
            r"\basap\b",
            r"\burgent\b",
            r"\bimmediately\b",
            r"\bright\s+now\b",
        ),
    ),

    TextRule(
        code="TEXT_URGENCY_DEADLINE",
        category="urgency",
        title="Ограниченный срок выполнения",
        description=(
            "В сообщении используется короткий срок, "
            "который может мешать пользователю "
            "обдумать и проверить запрос."
        ),
        score=10,
        severity="medium",
        patterns=(
            r"\bв\s+течение\s+\d+\s+минут",
            r"\bв\s+ближайшие\s+\d+\s+минут",
            r"\bдо\s+конца\s+дня\b",
            r"\bдо\s+конца\s+часа\b",
            r"\bосталось\s+\d+\s+минут",
            r"\bwithin\s+\d+\s+minutes\b",
            r"\bwithin\s+\d+\s+hours\b",
            r"\bbefore\s+the\s+end\s+of\s+the\s+day\b",
        ),
    ),

    TextRule(
        code="TEXT_THREAT_ACCOUNT",
        category="threat",
        title="Угроза блокировки доступа",
        description=(
            "Пользователя пугают блокировкой "
            "учётной записи, карты или доступа."
        ),
        score=20,
        severity="high",
        patterns=(
            r"\bаккаунт\w*\s+будет\s+заблокирован",
            r"\bуч[её]тн\w+\s+запис\w+\s+будет\s+заблокирован",
            r"\bдоступ\s+будет\s+ограничен",
            r"\bкарт\w+\s+будет\s+заблокирован",
            r"\bприостанов\w+\s+действи\w+\s+аккаунт",
            r"\baccount\s+will\s+be\s+(?:blocked|suspended)",
            r"\baccess\s+will\s+be\s+restricted",
            r"\bcard\s+will\s+be\s+blocked",
        ),
    ),

    TextRule(
        code="TEXT_THREAT_PUNISHMENT",
        category="threat",
        title="Запугивание последствиями",
        description=(
            "Сообщение содержит угрозу штрафа, "
            "увольнения, проверки или других санкций."
        ),
        score=20,
        severity="high",
        patterns=(
            r"\bштраф\w*\b",
            r"\bувольнен\w*\b",
            r"\bдисциплинарн\w+\s+взыскан",
            r"\bслужебн\w+\s+проверк",
            r"\bпередадим\s+дело\b",
            r"\blegal\s+action\b",
            r"\btermination\b",
            r"\bpenalt(?:y|ies)\b",
        ),
    ),

    TextRule(
        code="TEXT_AUTHORITY_SECURITY",
        category="authority",
        title="Давление авторитетом службы",
        description=(
            "Автор сообщения представляется службой "
            "безопасности, банком, администратором "
            "или другой доверенной организацией."
        ),
        score=12,
        severity="medium",
        patterns=(
            r"\bслужб\w+\s+безопасност",
            r"\bтехническ\w+\s+поддержк",
            r"\bсистемн\w+\s+администратор",
            r"\bадминистраци\w+\s+компани",
            r"\bпредставител\w+\s+банк",
            r"\bsecurity\s+department\b",
            r"\btechnical\s+support\b",
            r"\bsystem\s+administrator\b",
            r"\bbank\s+representative\b",
        ),
    ),

    TextRule(
        code="TEXT_AUTHORITY_EXECUTIVE",
        category="authority",
        title="Давление руководящим статусом",
        description=(
            "Сообщение ссылается на директора, "
            "руководителя или руководство компании."
        ),
        score=12,
        severity="medium",
        patterns=(
            r"\bгенеральн\w+\s+директор",
            r"\bдиректор\s+попросил",
            r"\bпо\s+поручению\s+руководств",
            r"\bприказ\s+руководител",
            r"\bceo\s+requested\b",
            r"\bmanagement\s+requested\b",
            r"\bon\s+behalf\s+of\s+the\s+director\b",
        ),
    ),

    TextRule(
        code="TEXT_SECRECY_REQUEST",
        category="secrecy",
        title="Требование сохранить секретность",
        description=(
            "Пользователя просят не обсуждать запрос "
            "с коллегами или руководством."
        ),
        score=15,
        severity="medium",
        patterns=(
            r"\bникому\s+не\s+говори",
            r"\bникому\s+не\s+сообщай",
            r"\bне\s+обсуждай\s+это\b",
            r"\bмежду\s+нами\b",
            r"\bстрого\s+конфиденциально\b",
            r"\bне\s+связывайся\s+с\s+руководител",
            r"\bdo\s+not\s+tell\s+anyone\b",
            r"\bkeep\s+this\s+confidential\b",
            r"\bbetween\s+you\s+and\s+me\b",
        ),
    ),

    TextRule(
        code="TEXT_CREDENTIALS_PASSWORD_OR_CODE",
        category="credentials",
        title="Запрос пароля или кода подтверждения",
        description=(
            "Сообщение может запрашивать пароль, "
            "одноразовый код или код из SMS."
        ),
        score=30,
        severity="high",
        patterns=(
            r"\bсообщите\s+(?:ваш\s+)?парол",
            r"\bпришлите\s+(?:ваш\s+)?парол",
            r"\bвведите\s+(?:ваш\s+)?парол",
            r"\bпередайте\s+код\s+из\s+смс",
            r"\bсообщите\s+код\s+из\s+смс",
            r"\bпришлите\s+код\s+подтверждения",
            r"\bодноразов\w+\s+код",
            r"\botp[\s-]?код\b",
            r"\bverification\s+code\b",
            r"\bone[\s-]?time\s+password\b",
            r"\bsend\s+(?:your\s+)?password\b",
            r"\benter\s+(?:your\s+)?password\b",
        ),
    ),

    TextRule(
        code="TEXT_CREDENTIALS_CARD_DATA",
        category="credentials",
        title="Запрос платёжных реквизитов",
        description=(
            "Сообщение запрашивает данные карты, "
            "CVV/CVC или PIN-код."
        ),
        score=30,
        severity="high",
        patterns=(
            r"\bномер\s+карт",
            r"\bданн\w+\s+банковск\w+\s+карт",
            r"\bcvv\b",
            r"\bcvc\b",
            r"\bпин[\s-]?код\b",
            r"\bcard\s+number\b",
            r"\bcard\s+details\b",
            r"\bpin\s+code\b",
        ),
    ),

    TextRule(
        code="TEXT_CREDENTIALS_RECOVERY_PHRASE",
        category="credentials",
        title="Запрос секретной или seed-фразы",
        description=(
            "Сообщение запрашивает секретную фразу, "
            "seed-фразу или ключ восстановления."
        ),
        score=35,
        severity="high",
        patterns=(
            r"\bseed[\s-]?фраз",
            r"\bсид[\s-]?фраз",
            r"\bсекретн\w+\s+фраз",
            r"\bфраз\w+\s+восстановлен",
            r"\brecovery\s+phrase\b",
            r"\bseed\s+phrase\b",
            r"\bprivate\s+key\b",
        ),
    ),

    TextRule(
        code="TEXT_FINANCIAL_TRANSFER",
        category="financial",
        title="Запрос перевода денежных средств",
        description=(
            "Сообщение требует выполнить перевод, "
            "оплату или отправить банковские реквизиты."
        ),
        score=20,
        severity="high",
        patterns=(
            r"\bсделайте\s+перевод\b",
            r"\bпереведите\s+деньги\b",
            r"\bоплатите\s+сч[её]т\b",
            r"\bсрочн\w+\s+оплат",
            r"\bотправьте\s+реквизит",
            r"\bперевод\s+на\s+карт",
            r"\bmake\s+a\s+transfer\b",
            r"\bsend\s+the\s+money\b",
            r"\bpay\s+the\s+invoice\b",
        ),
    ),

    TextRule(
        code="TEXT_FINANCIAL_ALTERNATIVE_PAYMENT",
        category="financial",
        title="Необычный способ оплаты",
        description=(
            "В сообщении запрашиваются криптовалюта, "
            "подарочные карты или другие трудно "
            "возвращаемые способы оплаты."
        ),
        score=25,
        severity="high",
        patterns=(
            r"\bкриптовалют",
            r"\bбиткоин",
            r"\busdt\b",
            r"\bподарочн\w+\s+карт",
            r"\bgift\s+card",
            r"\bbitcoin\b",
            r"\bcrypto(?:currency)?\b",
        ),
    ),

    TextRule(
        code="TEXT_REWARD_PRIZE",
        category="reward",
        title="Обещание выигрыша или вознаграждения",
        description=(
            "Сообщение обещает неожиданный выигрыш, "
            "подарок, компенсацию или денежную выплату."
        ),
        score=15,
        severity="medium",
        patterns=(
            r"\bвы\s+выиграли\b",
            r"\bвы\s+стали\s+победител",
            r"\bполучите\s+подарок\b",
            r"\bденежн\w+\s+компенсаци",
            r"\bвам\s+одобрен\w+\s+выплат",
            r"\byou\s+have\s+won\b",
            r"\bclaim\s+your\s+prize\b",
            r"\bcash\s+reward\b",
        ),
    ),

    TextRule(
        code="TEXT_ACTION_OPEN_LINK_OR_FILE",
        category="action",
        title="Призыв открыть ссылку или вложение",
        description=(
            "Пользователя убеждают перейти по ссылке "
            "или открыть присланный файл."
        ),
        score=15,
        severity="medium",
        patterns=(
            r"\bперейдите\s+по\s+ссылке\b",
            r"\bнажмите\s+на\s+ссылку\b",
            r"\bоткройте\s+вложение\b",
            r"\bоткройте\s+файл\b",
            r"\bознакомьтесь\s+с\s+вложением\b",
            r"\bclick\s+(?:on\s+)?the\s+link\b",
            r"\bopen\s+the\s+attachment\b",
            r"\bopen\s+the\s+file\b",
        ),
    ),

    TextRule(
        code="TEXT_ACTION_INSTALL_SOFTWARE",
        category="action",
        title="Требование установить программу",
        description=(
            "Сообщение предлагает скачать, установить "
            "или запустить программное обеспечение."
        ),
        score=20,
        severity="high",
        patterns=(
            r"\bскачайте\s+программ",
            r"\bустановите\s+приложение\b",
            r"\bзапустите\s+файл\b",
            r"\bвключите\s+удал[её]нн\w+\s+доступ\b",
            r"\bdownload\s+the\s+application\b",
            r"\binstall\s+the\s+software\b",
            r"\brun\s+the\s+file\b",
            r"\benable\s+remote\s+access\b",
        ),
    ),
)


def normalize_text(
    text: str,
) -> str:
    """
    Нормализует Unicode и пробелы,
    сохраняя содержание сообщения.
    """

    normalized = unicodedata.normalize(
        "NFKC",
        text,
    )

    normalized = re.sub(
        r"[ \t]+",
        " ",
        normalized,
    )

    normalized = re.sub(
        r"\n{3,}",
        "\n\n",
        normalized,
    )

    return normalized.strip()


def find_unique_matches(
    *,
    text: str,
    patterns: tuple[str, ...],
    limit: int = 5,
) -> list[str]:
    """
    Возвращает уникальные фрагменты,
    найденные регулярными выражениями.
    """

    matches: list[str] = []

    seen: set[str] = set()

    for pattern in patterns:
        for match in re.finditer(
            pattern,
            text,
            flags=re.IGNORECASE,
        ):
            fragment = (
                match.group(0)
                .strip()
            )

            comparison_key = (
                fragment.casefold()
            )

            if comparison_key in seen:
                continue

            seen.add(
                comparison_key
            )

            matches.append(
                fragment
            )

            if len(matches) >= limit:
                return matches

    return matches


def evaluate_text_rules(
    text: str,
) -> list[TextEvidence]:
    """
    Применяет правила и ограничивает
    суммарный вклад каждой категории.

    Повтор одного и того же приёма
    не может бесконечно увеличивать риск.
    """

    normalized_text = normalize_text(
        text
    )

    category_scores: dict[
        TextCategory,
        int,
    ] = {
        category: 0
        for category
        in CATEGORY_SCORE_CAPS
    }

    evidence: list[
        TextEvidence
    ] = []

    for rule in TEXT_RULES:
        matches = find_unique_matches(
            text=normalized_text,
            patterns=rule.patterns,
        )

        if not matches:
            continue

        category_cap = (
            CATEGORY_SCORE_CAPS[
                rule.category
            ]
        )

        remaining_score = max(
            0,
            category_cap
            - category_scores[
                rule.category
            ],
        )

        if remaining_score == 0:
            continue

        applied_score = min(
            rule.score,
            remaining_score,
        )

        category_scores[
            rule.category
        ] += applied_score

        evidence.append(
            TextEvidence(
                code=rule.code,
                category=rule.category,
                title=rule.title,
                description=(
                    rule.description
                ),
                score=applied_score,
                severity=rule.severity,
                matched_fragments=matches,
            )
        )

    evidence.sort(
        key=lambda item: (
            item.score,
            item.code,
        ),
        reverse=True,
    )

    return evidence