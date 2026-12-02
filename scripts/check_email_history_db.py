import sqlite3
from pathlib import Path


DATABASE_PATH = (
    Path(__file__)
    .resolve()
    .parents[1]
    / "data"
    / "phishing_analysis.db"
)


database = sqlite3.connect(
    DATABASE_PATH
)

try:
    table = database.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'email_analyses'
        """
    ).fetchone()

    print(
        "Database:",
        DATABASE_PATH,
    )

    print(
        "email_analyses:",
        table,
    )

    if table:
        count = database.execute(
            """
            SELECT COUNT(*)
            FROM email_analyses
            """
        ).fetchone()[0]

        print(
            "Количество записей:",
            count,
        )

finally:
    database.close()