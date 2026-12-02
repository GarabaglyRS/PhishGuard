from __future__ import annotations

import argparse
import json
import os
import sys

from pathlib import Path
from urllib.error import (
    HTTPError,
    URLError,
)
from urllib.request import (
    Request,
    urlopen,
)

from collector_stub.events import (
    build_email_event,
    build_messenger_event,
)


COLLECTOR_DIR = (
    Path(__file__)
    .resolve()
    .parent
)

FIXTURES_DIR = (
    COLLECTOR_DIR
    / "fixtures"
)

DEFAULT_INTAKE_URL = os.getenv(
    "INTAKE_URL",
    (
        "http://127.0.0.1:8000"
        "/api/v1/intake/events"
    ),
).strip()

DEFAULT_CORPORATE_DOMAIN = (
    os.getenv(
        "CORPORATE_EMAIL_DOMAIN",
        "company.test",
    )
    .strip()
)


def _post_event(
    *,
    intake_url: str,
    event: dict,
) -> bool:
    """
    Отправляет NormalizedEvent
    в Analysis Module.

    Используется только стандартная
    библиотека Python, поэтому
    collector_stub не требует
    отдельной HTTP-зависимости.
    """

    payload = json.dumps(
        event,
        ensure_ascii=False,
    ).encode(
        "utf-8"
    )

    request = Request(
        intake_url,
        data=payload,
        headers={
            "Content-Type": (
                "application/json"
            ),
            "Accept": (
                "application/json"
            ),
        },
        method="POST",
    )

    try:
        with urlopen(
            request,
            timeout=15,
        ) as response:
            body = (
                response.read()
                .decode("utf-8")
            )

            print(
                "[ACCEPTED]",
                event["channel"],
                event["event_id"],
            )

            if body:
                print(
                    body
                )

            return True

    except HTTPError as exc:
        body = (
            exc.read()
            .decode(
                "utf-8",
                errors="replace",
            )
        )

        print(
            "[HTTP ERROR]",
            exc.code,
            event["channel"],
            event["event_id"],
        )

        if body:
            print(
                body
            )

        return False

    except URLError as exc:
        print(
            "[CONNECTION ERROR]",
            event["channel"],
            event["event_id"],
            str(
                exc.reason
            ),
        )

        return False


def _load_events(
    *,
    channel: str,
    corporate_domain: str,
) -> list[dict]:
    events: list[dict] = []

    if channel in {
        "all",
        "email",
    }:
        email_dir = (
            FIXTURES_DIR
            / "email"
        )

        for fixture_path in sorted(
            email_dir.glob(
                "*.eml"
            )
        ):
            events.append(
                build_email_event(
                    fixture_path=(
                        fixture_path
                    ),
                    corporate_domain=(
                        corporate_domain
                    ),
                )
            )

    if channel in {
        "all",
        "messenger",
    }:
        messenger_dir = (
            FIXTURES_DIR
            / "messenger"
        )

        for fixture_path in sorted(
            messenger_dir.glob(
                "*.json"
            )
        ):
            events.append(
                build_messenger_event(
                    fixture_path=(
                        fixture_path
                    ),
                )
            )

    return events


def _print_event(
    event: dict,
) -> None:
    print(
        json.dumps(
            event,
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Эмулятор модуля сбора "
            "данных дипломного стенда."
        )
    )

    parser.add_argument(
        "--channel",
        choices=[
            "all",
            "email",
            "messenger",
        ],
        default="all",
        help=(
            "Какие тестовые события "
            "обработать."
        ),
    )

    parser.add_argument(
        "--intake-url",
        default=(
            DEFAULT_INTAKE_URL
        ),
        help=(
            "URL Intake API "
            "модуля анализа."
        ),
    )

    parser.add_argument(
        "--corporate-domain",
        default=(
            DEFAULT_CORPORATE_DOMAIN
        ),
        help=(
            "Корпоративный email-домен "
            "для транспортного контекста."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Только сформировать "
            "NormalizedEvent и вывести "
            "его без HTTP-отправки."
        ),
    )

    args = parser.parse_args()

    events = _load_events(
        channel=args.channel,
        corporate_domain=(
            args.corporate_domain
        ),
    )

    if not events:
        print(
            "Тестовые события "
            "не найдены."
        )

        return 1

    print(
        "Collector Stub:",
        f"подготовлено событий: {len(events)}",
    )

    if args.dry_run:
        for event in events:
            _print_event(
                event
            )

        return 0

    failures = 0

    for event in events:
        success = _post_event(
            intake_url=(
                args.intake_url
            ),
            event=event,
        )

        if not success:
            failures += 1

    if failures:
        print(
            "Collector Stub:",
            f"ошибок доставки: {failures}",
        )

        return 1

    print(
        "Collector Stub:",
        "все события приняты."
    )

    return 0


if __name__ == "__main__":
    sys.exit(
        main()
    )