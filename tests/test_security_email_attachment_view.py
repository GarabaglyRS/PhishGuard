from __future__ import annotations

from types import SimpleNamespace

from app.db.models.analysis import (
    AnalysisJobRecord,
    EmailAnalysisRecord,
)
from app.web.security_routes import (
    _build_email_analysis_view,
)


class FakeDatabase:

    def __init__(
        self,
        values: dict,
    ):
        self.values = values

    def get(
        self,
        model,
        key,
    ):
        return self.values.get(
            (
                model,
                key,
            )
        )


def test_email_attachment_view_contains_three_safe_results() -> None:

    security_event = SimpleNamespace(
        channel="email",

        primary_analysis_job_id=(
            "email-job-1"
        ),
    )

    email_job = SimpleNamespace(
        id="email-job-1",

        analysis_type="email",

        result_record_id=(
            "email-analysis-1"
        ),
    )

    email_analysis = SimpleNamespace(
        id="email-analysis-1",

        attachment_count=3,

        attachment_score=100,

        attachment_results=[
            {
                "extension": "pdf",

                "content_type": (
                    "application/pdf"
                ),

                "size_bytes": 794,

                "sha256": (
                    "a" * 64
                ),

                "pdf_analysis": {
                    "score": 92,

                    "risk_level": (
                        "high"
                    ),

                    "structural_score": 0,

                    "text_score": 92,

                    "url_score": 0,

                    "page_count": 1,

                    "analysis_limited": False,

                    "has_javascript": False,

                    "has_launch_action": False,

                    "embedded_file_count": 0,

                    "url_count": 0,
                },
            },

            {
                "extension": "pdf",

                "content_type": (
                    "application/pdf"
                ),

                "size_bytes": 1060,

                "sha256": (
                    "b" * 64
                ),

                "pdf_analysis": {
                    "score": 100,

                    "risk_level": (
                        "high"
                    ),

                    "structural_score": 60,

                    "text_score": 86,

                    "url_score": 0,

                    "page_count": 1,

                    "analysis_limited": False,

                    "has_javascript": True,

                    "has_launch_action": False,

                    "embedded_file_count": 0,

                    "url_count": 0,
                },
            },

            {
                "extension": "txt",

                "content_type": (
                    "text/plain"
                ),

                "size_bytes": 71,

                "sha256": (
                    "c" * 64
                ),
            },
        ],
    )

    database = FakeDatabase(
        {
            (
                AnalysisJobRecord,
                "email-job-1",
            ): email_job,

            (
                EmailAnalysisRecord,
                "email-analysis-1",
            ): email_analysis,
        }
    )

    result = (
        _build_email_analysis_view(
            database=database,
            record=security_event,
        )
    )

    assert result is not None

    assert (
        result["attachment_count"]
        == 3
    )

    assert (
        result["attachment_score"]
        == 100
    )

    assert (
        result["pdf_count"]
        == 2
    )

    assert (
        result["non_pdf_count"]
        == 1
    )

    assert (
        len(
            result["attachments"]
        )
        == 3
    )

    first_pdf = (
        result["attachments"][0]
    )

    second_pdf = (
        result["attachments"][1]
    )

    text_attachment = (
        result["attachments"][2]
    )

    assert (
        first_pdf[
            "pdf_analysis"
        ][
            "score"
        ]
        == 92
    )

    assert (
        second_pdf[
            "pdf_analysis"
        ][
            "score"
        ]
        == 100
    )

    assert (
        second_pdf[
            "pdf_analysis"
        ][
            "has_javascript"
        ]
        is True
    )

    assert (
        text_attachment[
            "is_pdf"
        ]
        is False
    )

    assert (
        text_attachment[
            "pdf_analysis"
        ]
        is None
    )


def test_email_attachment_view_does_not_expose_filename_or_payload() -> None:

    security_event = SimpleNamespace(
        channel="email",

        primary_analysis_job_id=(
            "email-job-1"
        ),
    )

    email_job = SimpleNamespace(
        analysis_type="email",

        result_record_id=(
            "email-analysis-1"
        ),
    )

    email_analysis = SimpleNamespace(
        id="email-analysis-1",

        attachment_count=1,

        attachment_score=92,

        attachment_results=[
            {
                "extension": "pdf",

                "content_type": (
                    "application/pdf"
                ),

                "size_bytes": 794,

                "sha256": (
                    "a" * 64
                ),

                "pdf_analysis": {
                    "score": 92,

                    "risk_level": "high",

                    "structural_score": 0,

                    "text_score": 92,

                    "url_score": 0,

                    "page_count": 1,

                    "analysis_limited": False,

                    "has_javascript": False,

                    "has_launch_action": False,

                    "embedded_file_count": 0,

                    "url_count": 0,
                },
            }
        ],
    )

    database = FakeDatabase(
        {
            (
                AnalysisJobRecord,
                "email-job-1",
            ): email_job,

            (
                EmailAnalysisRecord,
                "email-analysis-1",
            ): email_analysis,
        }
    )

    result = (
        _build_email_analysis_view(
            database=database,
            record=security_event,
        )
    )

    assert result is not None

    rendered = str(
        result
    ).lower()

    assert (
        "meeting_agenda.pdf"
        not in rendered
    )

    assert (
        "security_notice.pdf"
        not in rendered
    )

    assert (
        "payload"
        not in rendered
    )

    assert (
        "urgent security verification"
        not in rendered
    )