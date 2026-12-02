# from __future__ import annotations

# import logging

# from sqlalchemy.orm import Session

# from app.analyzers.email.analyzer import (
#     analyze_email,
# )
# from app.services.analysis_job_service import (
#     mark_job_completed,
#     mark_job_failed,
#     mark_job_running,
# )
# from app.services.email_analysis_history_service import (
#     save_email_analysis,
# )


# logger = logging.getLogger(
#     "uvicorn.error"
# )


# def run_email_analysis_job(
#     *,
#     bind,
#     job_id: str,
#     raw_eml: bytes,
# ) -> None:
#     """
#     Фоновая пользовательская
#     проверка EML.

#     Исходный EML существует только
#     в памяти текущего процесса.
#     """

#     with Session(
#         bind=bind
#     ) as database:

#         try:

#             mark_job_running(
#                 database=database,

#                 job_id=job_id,

#                 progress=10,

#                 stage=(
#                     "Разбирается структура письма"
#                 ),
#             )


#             result = analyze_email(
#                 raw_eml
#             )


#             mark_job_running(
#                 database=database,

#                 job_id=job_id,

#                 progress=90,

#                 stage=(
#                     "Сохраняется результат"
#                 ),
#             )


#             record = save_email_analysis(
#                 result=result,
#                 database=database,
#             )


#             mark_job_completed(
#                 database=database,

#                 job_id=job_id,

#                 result_record_id=(
#                     record.id
#                 ),

#                 result_score=(
#                     result.score
#                 ),

#                 result_risk_level=(
#                     result.risk_level
#                 ),
#             )


#         except Exception:

#             database.rollback()

#             logger.exception(
#                 "Background EML analysis failed"
#             )

#             try:

#                 mark_job_failed(
#                     database=database,

#                     job_id=job_id,

#                     public_message=(
#                         "Не удалось завершить "
#                         "анализ электронного письма."
#                     ),
#                 )

#             except Exception:

#                 logger.exception(
#                     "Could not mark EML "
#                     "analysis job as failed"
#                 )

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.analyzers.email.analyzer import (
    analyze_email,
)
from app.services.analysis_job_service import (
    mark_job_completed,
    mark_job_failed,
    mark_job_running,
)
from app.services.email_analysis_history_service import (
    save_email_analysis,
)
from app.services.manual_email_attachment_job_service import (
    run_manual_email_document_jobs,
)


logger = logging.getLogger(
    "uvicorn.error"
)


def run_email_analysis_job(
    *,
    bind,
    job_id: str,
    raw_eml: bytes,
) -> None:
    """
    Фоновая пользовательская
    проверка EML.

    Pipeline:

        EML
            ↓
        Email Analyzer
            ↓
        privacy-safe Email result
            ↓
        PDF/DOCX/XLSX attachments
            ↓
        отдельные File Fast child jobs
            ↓
        существующий manual Deep handoff

    Важно:

    - Deep не запускается автоматически;
    - body EML не получает второй Deep;
    - Fast/Deep вложений не заменяют
      Email score;
    - исходный EML не сохраняется;
    - raw attachment не сохраняется;
    - ошибка одного вложения
      не ломает весь Email job.
    """

    with Session(
        bind=bind
    ) as database:

        try:

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=10,

                stage=(
                    "Разбирается структура письма"
                ),
            )

            result = analyze_email(
                raw_eml
            )

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=55,

                stage=(
                    "Сохраняется результат "
                    "анализа письма"
                ),
            )

            record = save_email_analysis(
                result=result,

                database=database,
            )

            # ---------------------------------
            # Отдельные документные jobs.
            #
            # EmailAnalysisRecord остаётся
            # основным Email-результатом.
            #
            # Attachment Fast / Deep живут
            # отдельно как child File jobs.
            # ---------------------------------

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=65,

                stage=(
                    "Анализируются вложенные "
                    "документы"
                ),
            )

            try:

                run_manual_email_document_jobs(
                    bind=bind,

                    email_job_id=(
                        job_id
                    ),

                    raw_eml=(
                        raw_eml
                    ),
                )

            except Exception:

                # Это дополнительный
                # attachment pipeline.
                #
                # Email Analyzer уже получил
                # корректный основной результат,
                # поэтому единичная техническая
                # ошибка materialization не должна
                # уничтожать весь Email report.
                logger.exception(
                    "Manual Email attachment "
                    "materialization failed"
                )

            mark_job_running(
                database=database,

                job_id=job_id,

                progress=95,

                stage=(
                    "Завершается анализ письма"
                ),
            )

            mark_job_completed(
                database=database,

                job_id=job_id,

                result_record_id=(
                    record.id
                ),

                result_score=(
                    result.score
                ),

                result_risk_level=(
                    result.risk_level
                ),
            )

        except Exception:

            database.rollback()

            logger.exception(
                "Background EML analysis failed"
            )

            try:

                mark_job_failed(
                    database=database,

                    job_id=job_id,

                    public_message=(
                        "Не удалось завершить "
                        "анализ электронного письма."
                    ),
                )

            except Exception:

                logger.exception(
                    "Could not mark EML "
                    "analysis job as failed"
                )