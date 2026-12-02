from __future__ import annotations

import hashlib
import json
import sqlite3

from pathlib import Path


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)


DATABASE_PATH = (
    PROJECT_ROOT
    / "data"
    / "phishing_analysis.db"
)


TEST_SUBJECTS = {
    "Плановая встреча",
    "Тестовое письмо",
}


def sha256_text(
    value: str,
) -> str:
    return hashlib.sha256(
        value.encode(
            "utf-8"
        )
    ).hexdigest()


TEST_SUBJECT_HASHES = {
    sha256_text(
        subject
    )
    for subject
    in TEST_SUBJECTS
}


database = sqlite3.connect(
    DATABASE_PATH
)


try:
    rows = database.execute(
        """
        SELECT
            id,
            subject_sha256,
            sender_domains,
            created_at
        FROM email_analyses
        """
    ).fetchall()

    records_to_delete: list[
        tuple[str]
    ] = []

    for (
        analysis_id,
        subject_sha256,
        sender_domains_raw,
        created_at,
    ) in rows:

        try:
            sender_domains = (
                json.loads(
                    sender_domains_raw
                    or "[]"
                )
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ):
            sender_domains = []

        is_test_subject = (
            subject_sha256
            in TEST_SUBJECT_HASHES
        )

        is_test_domain = (
            sender_domains
            == ["example.com"]
        )

        if (
            is_test_subject
            and is_test_domain
        ):
            records_to_delete.append(
                (
                    analysis_id,
                )
            )

            print(
                "Найдена тестовая запись:",
                analysis_id,
                created_at,
                sender_domains,
            )

    if not records_to_delete:
        print(
            "Тестовые записи "
            "для удаления не найдены."
        )

    else:
        database.executemany(
            """
            DELETE FROM email_analyses
            WHERE id = ?
            """,
            records_to_delete,
        )

        database.commit()

        print(
            "Удалено записей:",
            len(
                records_to_delete
            ),
        )

finally:
    database.close()