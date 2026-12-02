# # # from __future__ import annotations

# # # import logging

# # # from dataclasses import dataclass

# # # from sqlalchemy import select
# # # from sqlalchemy.orm import Session

# # # from app.db.models.analysis import (
# # #     AnalysisJobRecord,
# # # )
# # # from app.db.models.security_event import (
# # #     SecurityEventRecord,
# # # )
# # # from app.intake.schemas import (
# # #     ArtifactReference,
# # #     NormalizedMessengerEvent,
# # # )
# # # from app.services.analysis_job_service import (
# # #     create_analysis_job,
# # #     mark_job_failed,
# # # )
# # # from app.services.automatic_messenger_analysis_job_service import (
# # #     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
# # # )
# # # from app.services.automatic_messenger_artifact_service import (
# # #     resolve_messenger_pdf_artifact,
# # # )
# # # from app.services.file_analysis_job_service import (
# # #     run_pdf_fast_job,
# # # )


# # # logger = logging.getLogger(
# # #     "uvicorn.error"
# # # )


# # # @dataclass(
# # #     frozen=True
# # # )
# # # class AutomaticMessengerPdfJobPreparation:
# # #     job_id: str
# # #     created: bool


# # # def _find_pdf_artifact(
# # #     event: NormalizedMessengerEvent,
# # # ) -> ArtifactReference:
# # #     pdf_artifacts = [
# # #         artifact
# # #         for artifact
# # #         in event.artifacts
# # #         if artifact.type == "pdf"
# # #     ]

# # #     if len(
# # #         pdf_artifacts
# # #     ) != 1:
# # #         raise ValueError(
# # #             "MSG-AUTO-B текущего прототипа "
# # #             "ожидает ровно один PDF attachment."
# # #         )

# # #     return pdf_artifacts[0]


# # # def _find_existing_file_job(
# # #     *,
# # #     database: Session,
# # #     security_event: SecurityEventRecord,
# # # ) -> AnalysisJobRecord | None:
# # #     """
# # #     На текущем этапе поддерживается
# # #     один automatic PDF job на Messenger Event.

# # #     Если primary job уже является File job,
# # #     возвращаем его.

# # #     Если primary job является Text job,
# # #     ищем один дочерний File job.
# # #     """

# # #     primary_job_id = (
# # #         security_event
# # #         .primary_analysis_job_id
# # #     )

# # #     if primary_job_id is None:
# # #         return None

# # #     primary_job = database.get(
# # #         AnalysisJobRecord,
# # #         primary_job_id,
# # #     )

# # #     if primary_job is None:
# # #         raise RuntimeError(
# # #             "SecurityEvent ссылается "
# # #             "на отсутствующий AnalysisJob."
# # #         )

# # #     if (
# # #         primary_job.analysis_type == "file"
# # #         and primary_job.mode == "automatic"
# # #     ):
# # #         return primary_job

# # #     statement = (
# # #         select(
# # #             AnalysisJobRecord
# # #         )
# # #         .where(
# # #             AnalysisJobRecord.parent_job_id
# # #             == primary_job.id
# # #         )
# # #         .where(
# # #             AnalysisJobRecord.analysis_type
# # #             == "file"
# # #         )
# # #         .where(
# # #             AnalysisJobRecord.mode
# # #             == "automatic"
# # #         )
# # #         .order_by(
# # #             AnalysisJobRecord.created_at
# # #         )
# # #     )

# # #     return (
# # #         database.execute(
# # #             statement
# # #         )
# # #         .scalars()
# # #         .first()
# # #     )


# # # def prepare_automatic_messenger_pdf_job(
# # #     *,
# # #     database: Session,
# # #     security_event: SecurityEventRecord,
# # #     event: NormalizedMessengerEvent,
# # # ) -> AutomaticMessengerPdfJobPreparation:
# # #     """
# # #     Создаёт automatic File job
# # #     для PDF-вложения Messenger Event.

# # #     Routing score при этом
# # #     не превращается в File risk.
# # #     """

# # #     if (
# # #         security_event.channel
# # #         != "corporate_messenger"
# # #     ):
# # #         raise ValueError(
# # #             "SecurityEvent не является "
# # #             "Messenger Event."
# # #         )

# # #     if (
# # #         security_event.event_id
# # #         != str(
# # #             event.event_id
# # #         )
# # #     ):
# # #         raise ValueError(
# # #             "event_id не соответствует "
# # #             "SecurityEvent."
# # #         )

# # #     if (
# # #         security_event.routing_status
# # #         != "analysis_required"
# # #     ):
# # #         raise ValueError(
# # #             "PDF Fast разрешён только "
# # #             "после analysis_required."
# # #         )

# # #     _find_pdf_artifact(
# # #         event
# # #     )

# # #     existing = (
# # #         _find_existing_file_job(
# # #             database=database,
# # #             security_event=(
# # #                 security_event
# # #             ),
# # #         )
# # #     )

# # #     if existing is not None:
# # #         return (
# # #             AutomaticMessengerPdfJobPreparation(
# # #                 job_id=existing.id,
# # #                 created=False,
# # #             )
# # #         )

# # #     parent_job_id = (
# # #         security_event
# # #         .primary_analysis_job_id
# # #     )

# # #     job = create_analysis_job(
# # #         database=database,

# # #         owner_session_id=(
# # #             SYSTEM_AUTOMATION_OWNER_SESSION_ID
# # #         ),

# # #         analysis_type="file",

# # #         mode="automatic",

# # #         parent_job_id=(
# # #             parent_job_id
# # #         ),
# # #     )

# # #     # Если текста у события нет,
# # #     # File job становится primary.
# # #     if (
# # #         security_event
# # #         .primary_analysis_job_id
# # #         is None
# # #     ):
# # #         security_event.primary_analysis_job_id = (
# # #             job.id
# # #         )

# # #         security_event.processing_status = (
# # #             "queued_fast"
# # #         )

# # #         database.commit()

# # #         database.refresh(
# # #             security_event
# # #         )

# # #     return (
# # #         AutomaticMessengerPdfJobPreparation(
# # #             job_id=job.id,
# # #             created=True,
# # #         )
# # #     )


# # # def build_messenger_pdf_artifact_payload(
# # #     event: NormalizedMessengerEvent,
# # # ) -> dict:
# # #     """
# # #     Строит безопасный transport payload
# # #     для background worker.

# # #     Сам PDF здесь не копируется.
# # #     """

# # #     artifact = (
# # #         _find_pdf_artifact(
# # #             event
# # #         )
# # #     )

# # #     return {
# # #         "artifact_id": str(
# # #             artifact.artifact_id
# # #         ),

# # #         "type": (
# # #             artifact.type
# # #         ),

# # #         "ref": (
# # #             artifact.ref
# # #         ),

# # #         "filename": (
# # #             artifact.filename
# # #         ),

# # #         "content_type": (
# # #             artifact.content_type
# # #         ),

# # #         "sha256": (
# # #             artifact.sha256
# # #         ),

# # #         "size_bytes": (
# # #             artifact.size_bytes
# # #         ),
# # #     }


# # # def run_automatic_messenger_pdf_job(
# # #     *,
# # #     bind,
# # #     security_event_id: str,
# # #     job_id: str,
# # #     artifact: dict,
# # # ) -> None:
# # #     """
# # #     Разрешает synthetic artifact,
# # #     проверяет SHA-256/размер
# # #     и передаёт bytes в существующий
# # #     run_pdf_fast_job().

# # #     Raw PDF в БД не сохраняется.
# # #     """

# # #     try:
# # #         resolved = (
# # #             resolve_messenger_pdf_artifact(
# # #                 artifact=artifact
# # #             )
# # #         )

# # #         with Session(
# # #             bind=bind
# # #         ) as database:

# # #             security_event = database.get(
# # #                 SecurityEventRecord,
# # #                 security_event_id,
# # #             )

# # #             if security_event is None:
# # #                 raise RuntimeError(
# # #                     "SecurityEvent не найден."
# # #                 )

# # #             job = database.get(
# # #                 AnalysisJobRecord,
# # #                 job_id,
# # #             )

# # #             if job is None:
# # #                 raise RuntimeError(
# # #                     "AnalysisJob не найден."
# # #                 )

# # #             is_primary_file_job = (
# # #                 security_event
# # #                 .primary_analysis_job_id
# # #                 == job.id
# # #             )

# # #             if is_primary_file_job:
# # #                 security_event.processing_status = (
# # #                     "analyzing_fast"
# # #                 )

# # #                 database.commit()

# # #         # Переиспользуем уже существующий
# # #         # PDF Fast worker.
# # #         run_pdf_fast_job(
# # #             bind=bind,
# # #             job_id=job_id,
# # #             raw_pdf=(
# # #                 resolved.raw_pdf
# # #             ),
# # #             filename=(
# # #                 resolved.filename
# # #             ),
# # #         )

# # #         # Если File job был primary
# # #         # (например attachment-only event),
# # #         # переносим его общий результат
# # #         # в SecurityEvent.
# # #         with Session(
# # #             bind=bind
# # #         ) as database:

# # #             security_event = database.get(
# # #                 SecurityEventRecord,
# # #                 security_event_id,
# # #             )

# # #             job = database.get(
# # #                 AnalysisJobRecord,
# # #                 job_id,
# # #             )

# # #             if (
# # #                 security_event is None
# # #                 or job is None
# # #             ):
# # #                 return

# # #             is_primary_file_job = (
# # #                 security_event
# # #                 .primary_analysis_job_id
# # #                 == job.id
# # #             )

# # #             if not is_primary_file_job:
# # #                 return

# # #             if job.status == "completed":

# # #                 security_event.fast_risk_score = (
# # #                     job.result_score
# # #                 )

# # #                 security_event.fast_risk_level = (
# # #                     job.result_risk_level
# # #                 )

# # #                 security_event.processing_status = (
# # #                     "fast_completed"
# # #                 )

# # #                 security_event.error_message = None

# # #                 database.commit()

# # #             elif job.status == "failed":

# # #                 security_event.processing_status = (
# # #                     "failed"
# # #                 )

# # #                 security_event.error_message = (
# # #                     "Не удалось завершить "
# # #                     "анализ PDF-вложения."
# # #                 )

# # #                 database.commit()

# # #     except Exception:

# # #         logger.exception(
# # #             "Automatic Messenger PDF "
# # #             "analysis failed"
# # #         )

# # #         with Session(
# # #             bind=bind
# # #         ) as database:

# # #             try:
# # #                 mark_job_failed(
# # #                     database=database,

# # #                     job_id=job_id,

# # #                     public_message=(
# # #                         "Не удалось завершить "
# # #                         "автоматический анализ "
# # #                         "PDF-вложения."
# # #                     ),
# # #                 )

# # #             except Exception:
# # #                 logger.exception(
# # #                     "Could not mark Messenger "
# # #                     "PDF job as failed"
# # #                 )

# # #             security_event = database.get(
# # #                 SecurityEventRecord,
# # #                 security_event_id,
# # #             )

# # #             if (
# # #                 security_event is not None
# # #                 and security_event
# # #                 .primary_analysis_job_id
# # #                 == job_id
# # #             ):
# # #                 security_event.processing_status = (
# # #                     "failed"
# # #                 )

# # #                 security_event.error_message = (
# # #                     "Не удалось завершить "
# # #                     "анализ PDF-вложения."
# # #                 )

# # #                 database.commit()

# # from __future__ import annotations

# # import logging

# # from dataclasses import dataclass

# # from sqlalchemy import select
# # from sqlalchemy.orm import Session

# # from app.db.models.analysis import (
# #     AnalysisJobRecord,
# #     FileAnalysisRecord,
# # )
# # from app.db.models.security_event import (
# #     SecurityEventRecord,
# # )
# # from app.intake.schemas import (
# #     ArtifactReference,
# #     NormalizedMessengerEvent,
# # )
# # from app.services.analysis_job_service import (
# #     create_analysis_job,
# #     mark_job_failed,
# # )
# # from app.services.automatic_deep_policy_service import (
# #     evaluate_automatic_deep_policy,
# # )
# # from app.services.automatic_messenger_analysis_job_service import (
# #     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
# # )
# # from app.services.automatic_messenger_artifact_service import (
# #     resolve_messenger_pdf_artifact,
# # )
# # from app.services.automatic_pdf_deep_job_service import (
# #     prepare_automatic_pdf_deep_job,
# # )
# # from app.services.file_analysis_job_service import (
# #     run_pdf_fast_job,
# # )
# # from app.services.pdf_deep_job_service import (
# #     run_pdf_deep_job,
# # )


# # logger = logging.getLogger(
# #     "uvicorn.error"
# # )


# # @dataclass(
# #     frozen=True
# # )
# # class AutomaticMessengerPdfJobPreparation:
# #     job_id: str

# #     created: bool


# # def _find_pdf_artifact(
# #     event: NormalizedMessengerEvent,
# # ) -> ArtifactReference:
# #     """
# #     Возвращает PDF-вложение Messenger Event.

# #     Текущий прототип MSG-AUTO-B поддерживает
# #     ровно один PDF attachment на событие.
# #     """

# #     pdf_artifacts = [
# #         artifact
# #         for artifact
# #         in event.artifacts
# #         if artifact.type == "pdf"
# #     ]

# #     if len(pdf_artifacts) != 1:
# #         raise ValueError(
# #             "MSG-AUTO-B текущего прототипа "
# #             "ожидает ровно один PDF attachment."
# #         )

# #     return pdf_artifacts[0]


# # def _find_existing_file_job(
# #     *,
# #     database: Session,
# #     security_event: SecurityEventRecord,
# # ) -> AnalysisJobRecord | None:
# #     """
# #     На текущем этапе поддерживается
# #     один automatic PDF job
# #     на Messenger Event.

# #     Если primary job уже является File job,
# #     возвращаем его.

# #     Если primary job является Text job,
# #     ищем один дочерний automatic File job.
# #     """

# #     primary_job_id = (
# #         security_event
# #         .primary_analysis_job_id
# #     )

# #     if primary_job_id is None:
# #         return None

# #     primary_job = database.get(
# #         AnalysisJobRecord,
# #         primary_job_id,
# #     )

# #     if primary_job is None:
# #         raise RuntimeError(
# #             "SecurityEvent ссылается "
# #             "на отсутствующий AnalysisJob."
# #         )

# #     if (
# #         primary_job.analysis_type == "file"
# #         and primary_job.mode == "automatic"
# #     ):
# #         return primary_job

# #     statement = (
# #         select(
# #             AnalysisJobRecord
# #         )
# #         .where(
# #             AnalysisJobRecord.parent_job_id
# #             == primary_job.id
# #         )
# #         .where(
# #             AnalysisJobRecord.analysis_type
# #             == "file"
# #         )
# #         .where(
# #             AnalysisJobRecord.mode
# #             == "automatic"
# #         )
# #         .order_by(
# #             AnalysisJobRecord.created_at
# #         )
# #     )

# #     return (
# #         database.execute(
# #             statement
# #         )
# #         .scalars()
# #         .first()
# #     )


# # def prepare_automatic_messenger_pdf_job(
# #     *,
# #     database: Session,
# #     security_event: SecurityEventRecord,
# #     event: NormalizedMessengerEvent,
# # ) -> AutomaticMessengerPdfJobPreparation:
# #     """
# #     Создаёт automatic File job
# #     для PDF-вложения Messenger Event.

# #     Routing score не становится
# #     File risk.
# #     """

# #     if (
# #         security_event.channel
# #         != "corporate_messenger"
# #     ):
# #         raise ValueError(
# #             "SecurityEvent не является "
# #             "Messenger Event."
# #         )

# #     if (
# #         security_event.event_id
# #         != str(event.event_id)
# #     ):
# #         raise ValueError(
# #             "event_id не соответствует "
# #             "SecurityEvent."
# #         )

# #     if (
# #         security_event.routing_status
# #         != "analysis_required"
# #     ):
# #         raise ValueError(
# #             "PDF Fast разрешён только "
# #             "после analysis_required."
# #         )

# #     _find_pdf_artifact(
# #         event
# #     )

# #     existing = (
# #         _find_existing_file_job(
# #             database=database,
# #             security_event=security_event,
# #         )
# #     )

# #     if existing is not None:
# #         return (
# #             AutomaticMessengerPdfJobPreparation(
# #                 job_id=existing.id,
# #                 created=False,
# #             )
# #         )

# #     parent_job_id = (
# #         security_event
# #         .primary_analysis_job_id
# #     )

# #     job = create_analysis_job(
# #         database=database,

# #         owner_session_id=(
# #             SYSTEM_AUTOMATION_OWNER_SESSION_ID
# #         ),

# #         analysis_type="file",

# #         mode="automatic",

# #         parent_job_id=parent_job_id,
# #     )

# #     # Если текста у события нет,
# #     # File job становится primary.
# #     if (
# #         security_event
# #         .primary_analysis_job_id
# #         is None
# #     ):
# #         security_event.primary_analysis_job_id = (
# #             job.id
# #         )

# #         security_event.processing_status = (
# #             "queued_fast"
# #         )

# #         database.commit()

# #         database.refresh(
# #             security_event
# #         )

# #     return (
# #         AutomaticMessengerPdfJobPreparation(
# #             job_id=job.id,
# #             created=True,
# #         )
# #     )


# # def build_messenger_pdf_artifact_payload(
# #     event: NormalizedMessengerEvent,
# # ) -> dict:
# #     """
# #     Строит transport payload
# #     для background worker.

# #     Сам PDF здесь не копируется.
# #     """

# #     artifact = _find_pdf_artifact(
# #         event
# #     )

# #     return {
# #         "artifact_id": str(
# #             artifact.artifact_id
# #         ),

# #         "type": artifact.type,

# #         "ref": artifact.ref,

# #         "filename": artifact.filename,

# #         "content_type": (
# #             artifact.content_type
# #         ),

# #         "sha256": artifact.sha256,

# #         "size_bytes": (
# #             artifact.size_bytes
# #         ),
# #     }


# # def _run_automatic_deep_if_required(
# #     *,
# #     bind,
# #     security_event_id: str,
# #     fast_job_id: str,
# #     raw_pdf: bytes,
# #     filename: str,
# # ) -> None:
# #     """
# #     Применяет Automatic Deep Policy
# #     после успешного PDF Fast.

# #     Fast risk не изменяется.

# #     Deep result сохраняется отдельно
# #     существующим Deep worker.
# #     """

# #     deep_job_id: str | None = None
# #     source_record_id: str | None = None

# #     with Session(
# #         bind=bind
# #     ) as database:

# #         security_event = database.get(
# #             SecurityEventRecord,
# #             security_event_id,
# #         )

# #         fast_job = database.get(
# #             AnalysisJobRecord,
# #             fast_job_id,
# #         )

# #         if (
# #             security_event is None
# #             or fast_job is None
# #         ):
# #             raise RuntimeError(
# #                 "Не удалось получить данные "
# #                 "для Automatic Deep Policy."
# #             )

# #         if (
# #             fast_job.status != "completed"
# #             or not fast_job.result_record_id
# #         ):
# #             return

# #         source = database.get(
# #             FileAnalysisRecord,
# #             fast_job.result_record_id,
# #         )

# #         if source is None:
# #             raise RuntimeError(
# #                 "Результат PDF Fast "
# #                 "не найден."
# #             )

# #         policy = (
# #             evaluate_automatic_deep_policy(
# #                 source
# #             )
# #         )

# #         if not policy.trigger:
# #             # Если Auto Deep не нужен,
# #             # явно сохраняем это состояние.
# #             #
# #             # Не очищаем причины существующего
# #             # уже запущенного Deep при возможном
# #             # повторном worker-вызове.
# #             if not security_event.deep_triggered:
# #                 security_event.deep_triggered = False
# #                 security_event.deep_trigger_reasons = []

# #                 database.commit()

# #             return

# #         preparation = (
# #             prepare_automatic_pdf_deep_job(
# #                 database=database,
# #                 fast_job_id=fast_job.id,
# #             )
# #         )

# #         security_event.deep_triggered = True

# #         security_event.deep_trigger_reasons = (
# #             policy.reasons
# #         )

# #         # Deep является отдельной стадией
# #         # всего автоматического события.
# #         if preparation.created:
# #             security_event.processing_status = (
# #                 "queued_deep"
# #             )

# #         database.commit()

# #         deep_job_id = (
# #             preparation.job_id
# #         )

# #         source_record_id = (
# #             preparation.source_record_id
# #         )

# #         # Если Deep уже существовал,
# #         # второй worker не запускаем.
# #         if not preparation.created:
# #             return

# #     # Deep worker открывает свою Session
# #     # и дополнительно проверяет:
# #     # owner, parent Fast job, SHA-256,
# #     # размер и фактический PDF type.
# #     result = run_pdf_deep_job(
# #         bind=bind,

# #         job_id=deep_job_id,

# #         raw_pdf=raw_pdf,

# #         filename=filename,

# #         source_record_id=(
# #             source_record_id
# #         ),
# #     )

# #     with Session(
# #         bind=bind
# #     ) as database:

# #         security_event = database.get(
# #             SecurityEventRecord,
# #             security_event_id,
# #         )

# #         if security_event is None:
# #             return

# #         if result == "completed":
# #             security_event.processing_status = (
# #                 "deep_completed"
# #             )

# #             security_event.error_message = None

# #         elif result == "failed":
# #             # Deep является дополнительной
# #             # стадией анализа.
# #             #
# #             # Ошибка Deep НЕ превращается
# #             # в HIGH phishing risk
# #             # и НЕ удаляет Fast result.
# #             security_event.processing_status = (
# #                 "deep_failed"
# #             )

# #             security_event.error_message = (
# #                 "Не удалось завершить "
# #                 "автоматический Deep Analysis PDF."
# #             )

# #         database.commit()


# # def run_automatic_messenger_pdf_job(
# #     *,
# #     bind,
# #     security_event_id: str,
# #     job_id: str,
# #     artifact: dict,
# # ) -> None:
# #     """
# #     Automatic Messenger PDF pipeline:

# #     artifact resolution
# #         ->
# #     PDF Fast
# #         ->
# #     Automatic Deep Policy
# #         ->
# #     optional PDF Deep.

# #     Raw PDF в БД не сохраняется.
# #     """

# #     try:
# #         resolved = (
# #             resolve_messenger_pdf_artifact(
# #                 artifact=artifact
# #             )
# #         )

# #         with Session(
# #             bind=bind
# #         ) as database:

# #             security_event = database.get(
# #                 SecurityEventRecord,
# #                 security_event_id,
# #             )

# #             if security_event is None:
# #                 raise RuntimeError(
# #                     "SecurityEvent не найден."
# #                 )

# #             job = database.get(
# #                 AnalysisJobRecord,
# #                 job_id,
# #             )

# #             if job is None:
# #                 raise RuntimeError(
# #                     "AnalysisJob не найден."
# #                 )

# #             is_primary_file_job = (
# #                 security_event
# #                 .primary_analysis_job_id
# #                 == job.id
# #             )

# #             if is_primary_file_job:
# #                 security_event.processing_status = (
# #                     "analyzing_fast"
# #                 )

# #                 database.commit()

# #         # Переиспользуем существующий
# #         # PDF Fast worker.
# #         run_pdf_fast_job(
# #             bind=bind,

# #             job_id=job_id,

# #             raw_pdf=(
# #                 resolved.raw_pdf
# #             ),

# #             filename=(
# #                 resolved.filename
# #             ),
# #         )

# #         fast_completed = False

# #         # Если File job был primary
# #         # (например attachment-only event),
# #         # переносим его Fast result
# #         # в SecurityEvent.
# #         with Session(
# #             bind=bind
# #         ) as database:

# #             security_event = database.get(
# #                 SecurityEventRecord,
# #                 security_event_id,
# #             )

# #             job = database.get(
# #                 AnalysisJobRecord,
# #                 job_id,
# #             )

# #             if (
# #                 security_event is None
# #                 or job is None
# #             ):
# #                 return

# #             fast_completed = (
# #                 job.status == "completed"
# #             )

# #             is_primary_file_job = (
# #                 security_event
# #                 .primary_analysis_job_id
# #                 == job.id
# #             )

# #             if is_primary_file_job:

# #                 if job.status == "completed":

# #                     security_event.fast_risk_score = (
# #                         job.result_score
# #                     )

# #                     security_event.fast_risk_level = (
# #                         job.result_risk_level
# #                     )

# #                     security_event.processing_status = (
# #                         "fast_completed"
# #                     )

# #                     security_event.error_message = None

# #                     database.commit()

# #                 elif job.status == "failed":

# #                     security_event.processing_status = (
# #                         "failed"
# #                     )

# #                     security_event.error_message = (
# #                         "Не удалось завершить "
# #                         "анализ PDF-вложения."
# #                     )

# #                     database.commit()

# #         # Deep Policy применяется
# #         # только после успешного Fast.
# #         if fast_completed:
# #             _run_automatic_deep_if_required(
# #                 bind=bind,

# #                 security_event_id=(
# #                     security_event_id
# #                 ),

# #                 fast_job_id=job_id,

# #                 raw_pdf=(
# #                     resolved.raw_pdf
# #                 ),

# #                 filename=(
# #                     resolved.filename
# #                 ),
# #             )

# #     except Exception:

# #         logger.exception(
# #             "Automatic Messenger PDF "
# #             "analysis failed"
# #         )

# #         with Session(
# #             bind=bind
# #         ) as database:

# #             try:
# #                 mark_job_failed(
# #                     database=database,

# #                     job_id=job_id,

# #                     public_message=(
# #                         "Не удалось завершить "
# #                         "автоматический анализ "
# #                         "PDF-вложения."
# #                     ),
# #                 )

# #             except Exception:
# #                 logger.exception(
# #                     "Could not mark Messenger "
# #                     "PDF job as failed"
# #                 )

# #             security_event = database.get(
# #                 SecurityEventRecord,
# #                 security_event_id,
# #             )

# #             if (
# #                 security_event is not None
# #                 and security_event
# #                 .primary_analysis_job_id
# #                 == job_id
# #             ):
# #                 security_event.processing_status = (
# #                     "failed"
# #                 )

# #                 security_event.error_message = (
# #                     "Не удалось завершить "
# #                     "анализ PDF-вложения."
# #                 )

# #                 database.commit()


# from __future__ import annotations

# import logging

# from dataclasses import dataclass

# from sqlalchemy import select
# from sqlalchemy.orm import Session

# from app.db.models.analysis import (
#     AnalysisJobRecord,
#     FileAnalysisRecord,
#     utc_now,
# )
# from app.db.models.deep_document_analysis import (
#     DeepDocumentAnalysisRecord,
# )
# from app.db.models.security_event import (
#     SecurityEventRecord,
# )
# from app.intake.schemas import (
#     ArtifactReference,
#     NormalizedMessengerEvent,
# )
# from app.services.analysis_job_service import (
#     create_analysis_job,
#     mark_job_failed,
# )
# from app.services.automatic_deep_policy_service import (
#     evaluate_automatic_deep_policy,
# )
# from app.services.automatic_messenger_analysis_job_service import (
#     SYSTEM_AUTOMATION_OWNER_SESSION_ID,
# )
# from app.services.automatic_messenger_artifact_service import (
#     resolve_messenger_pdf_artifact,
# )
# from app.services.automatic_pdf_deep_job_service import (
#     prepare_automatic_pdf_deep_job,
# )
# from app.services.decision_policy_service import (
#     evaluate_decision_policy,
# )
# from app.services.file_analysis_job_service import (
#     run_pdf_fast_job,
# )
# from app.services.pdf_deep_job_service import (
#     run_pdf_deep_job,
# )


# logger = logging.getLogger(
#     "uvicorn.error"
# )


# @dataclass(
#     frozen=True
# )
# class AutomaticMessengerPdfJobPreparation:
#     job_id: str
#     created: bool


# def _find_pdf_artifact(
#     event: NormalizedMessengerEvent,
# ) -> ArtifactReference:
#     """
#     Возвращает единственное PDF-вложение
#     Messenger Event.

#     Текущий прототип поддерживает
#     один PDF на Messenger Event.
#     """

#     pdf_artifacts = [
#         artifact
#         for artifact in event.artifacts
#         if artifact.type == "pdf"
#     ]

#     if len(pdf_artifacts) != 1:
#         raise ValueError(
#             "MSG-AUTO-B текущего прототипа "
#             "ожидает ровно один PDF attachment."
#         )

#     return pdf_artifacts[0]


# def _find_existing_file_job(
#     *,
#     database: Session,
#     security_event: SecurityEventRecord,
# ) -> AnalysisJobRecord | None:
#     """
#     Ищет уже существующий automatic PDF job.

#     Если File job является primary —
#     возвращает его.

#     Если primary является Text job —
#     ищет дочерний File job.
#     """

#     primary_job_id = (
#         security_event.primary_analysis_job_id
#     )

#     if primary_job_id is None:
#         return None

#     primary_job = database.get(
#         AnalysisJobRecord,
#         primary_job_id,
#     )

#     if primary_job is None:
#         raise RuntimeError(
#             "SecurityEvent ссылается "
#             "на отсутствующий AnalysisJob."
#         )

#     if (
#         primary_job.analysis_type == "file"
#         and primary_job.mode == "automatic"
#     ):
#         return primary_job

#     statement = (
#         select(
#             AnalysisJobRecord
#         )
#         .where(
#             AnalysisJobRecord.parent_job_id
#             == primary_job.id
#         )
#         .where(
#             AnalysisJobRecord.analysis_type
#             == "file"
#         )
#         .where(
#             AnalysisJobRecord.mode
#             == "automatic"
#         )
#         .order_by(
#             AnalysisJobRecord.created_at
#         )
#     )

#     return (
#         database.execute(
#             statement
#         )
#         .scalars()
#         .first()
#     )


# def prepare_automatic_messenger_pdf_job(
#     *,
#     database: Session,
#     security_event: SecurityEventRecord,
#     event: NormalizedMessengerEvent,
# ) -> AutomaticMessengerPdfJobPreparation:
#     """
#     Создаёт automatic File job
#     для PDF-вложения Messenger Event.

#     Routing score не становится
#     File risk.
#     """

#     if (
#         security_event.channel
#         != "corporate_messenger"
#     ):
#         raise ValueError(
#             "SecurityEvent не является "
#             "Messenger Event."
#         )

#     if (
#         security_event.event_id
#         != str(event.event_id)
#     ):
#         raise ValueError(
#             "event_id не соответствует "
#             "SecurityEvent."
#         )

#     if (
#         security_event.routing_status
#         != "analysis_required"
#     ):
#         raise ValueError(
#             "PDF Fast разрешён только "
#             "после analysis_required."
#         )

#     _find_pdf_artifact(
#         event
#     )

#     existing = (
#         _find_existing_file_job(
#             database=database,
#             security_event=security_event,
#         )
#     )

#     if existing is not None:
#         return (
#             AutomaticMessengerPdfJobPreparation(
#                 job_id=existing.id,
#                 created=False,
#             )
#         )

#     parent_job_id = (
#         security_event.primary_analysis_job_id
#     )

#     job = create_analysis_job(
#         database=database,

#         owner_session_id=(
#             SYSTEM_AUTOMATION_OWNER_SESSION_ID
#         ),

#         analysis_type="file",

#         mode="automatic",

#         parent_job_id=parent_job_id,
#     )

#     # Если в событии нет Text job,
#     # PDF становится primary analysis.
#     if (
#         security_event.primary_analysis_job_id
#         is None
#     ):
#         security_event.primary_analysis_job_id = (
#             job.id
#         )

#         security_event.processing_status = (
#             "queued_fast"
#         )

#         database.commit()

#         database.refresh(
#             security_event
#         )

#     return (
#         AutomaticMessengerPdfJobPreparation(
#             job_id=job.id,
#             created=True,
#         )
#     )


# def build_messenger_pdf_artifact_payload(
#     event: NormalizedMessengerEvent,
# ) -> dict:
#     """
#     Формирует transport payload
#     для background worker.

#     Raw PDF сюда не копируется.
#     """

#     artifact = _find_pdf_artifact(
#         event
#     )

#     return {
#         "artifact_id": str(
#             artifact.artifact_id
#         ),

#         "type": artifact.type,

#         "ref": artifact.ref,

#         "filename": artifact.filename,

#         "content_type": (
#             artifact.content_type
#         ),

#         "sha256": artifact.sha256,

#         "size_bytes": (
#             artifact.size_bytes
#         ),
#     }


# def _find_deep_job(
#     *,
#     database: Session,
#     fast_job_id: str,
# ) -> AnalysisJobRecord | None:
#     """
#     Ищет Deep child job
#     конкретного PDF Fast job.
#     """

#     statement = (
#         select(
#             AnalysisJobRecord
#         )
#         .where(
#             AnalysisJobRecord.parent_job_id
#             == fast_job_id
#         )
#         .where(
#             AnalysisJobRecord.analysis_type
#             == "file"
#         )
#         .where(
#             AnalysisJobRecord.mode
#             == "deep"
#         )
#         .order_by(
#             AnalysisJobRecord.created_at.desc()
#         )
#     )

#     return (
#         database.execute(
#             statement
#         )
#         .scalars()
#         .first()
#     )


# def _has_decisive_pdf_fast_signal(
#     source: FileAnalysisRecord,
# ) -> bool:
#     """
#     Сильный независимый PDF Fast signal.

#     Такой сигнал не нуждается
#     в подтверждении через Deep.
#     """

#     structural_score = int(
#         source.structural_score
#         or 0
#     )

#     url_score = int(
#         source.url_score
#         or 0
#     )

#     return (
#         structural_score >= 60
#         or bool(
#             source.has_javascript
#         )
#         or bool(
#             source.has_launch_action
#         )
#         or url_score >= 60
#     )


# def _collect_fast_scores(
#     *,
#     security_event: SecurityEventRecord,
#     pdf_fast_job: AnalysisJobRecord,
# ) -> list[int]:
#     """
#     Собирает Fast-результаты,
#     относящиеся к одному Messenger Event.

#     Например:

#     Text Fast
#     +
#     PDF Fast.

#     Routing сюда не входит.
#     """

#     scores: list[int] = []

#     if (
#         security_event.fast_risk_score
#         is not None
#     ):
#         scores.append(
#             int(
#                 security_event.fast_risk_score
#             )
#         )

#     if (
#         pdf_fast_job.result_score
#         is not None
#     ):
#         pdf_score = int(
#             pdf_fast_job.result_score
#         )

#         if pdf_score not in scores:
#             scores.append(
#                 pdf_score
#             )

#     return scores


# def _apply_messenger_decision_policy(
#     *,
#     database: Session,
#     security_event: SecurityEventRecord,
#     pdf_fast_job: AnalysisJobRecord,
#     pdf_source: FileAnalysisRecord,
#     processing_failed: bool = False,
# ) -> None:
#     """
#     Применяет Decision Policy
#     к уже полученным результатам
#     Messenger Event.

#     Decision Policy:

#     - не меняет Routing;
#     - не меняет Fast;
#     - не меняет Deep;
#     - не складывает их score.

#     Она только определяет
#     дальнейшее действие.
#     """

#     deep_job = _find_deep_job(
#         database=database,
#         fast_job_id=pdf_fast_job.id,
#     )

#     deep_status: str | None = None
#     deep_decision: str | None = None

#     if deep_job is not None:
#         deep_status = (
#             deep_job.status
#         )

#         if (
#             deep_job.result_record_id
#             is not None
#         ):
#             deep_result = database.get(
#                 DeepDocumentAnalysisRecord,
#                 deep_job.result_record_id,
#             )

#             if deep_result is not None:
#                 deep_decision = (
#                     deep_result.decision
#                 )

#     result = evaluate_decision_policy(
#         fast_scores=(
#             _collect_fast_scores(
#                 security_event=security_event,
#                 pdf_fast_job=pdf_fast_job,
#             )
#         ),

#         decisive_fast_signal=(
#             _has_decisive_pdf_fast_signal(
#                 pdf_source
#             )
#         ),

#         deep_triggered=(
#             security_event.deep_triggered
#         ),

#         deep_status=deep_status,

#         deep_decision=deep_decision,

#         processing_failed=(
#             processing_failed
#         ),
#     )

#     security_event.decision = (
#         result.decision
#     )

#     security_event.decision_reasons = (
#         result.reasons
#     )

#     if result.decision is None:
#         security_event.evaluated_at = None

#     else:
#         security_event.evaluated_at = (
#             utc_now()
#         )

#     database.commit()


# def _run_automatic_deep_if_required(
#     *,
#     bind,
#     security_event_id: str,
#     fast_job_id: str,
#     raw_pdf: bytes,
#     filename: str,
# ) -> None:
#     """
#     Применяет Automatic Deep Policy
#     после успешного PDF Fast.

#     После Fast/Deep также применяется
#     Decision Policy.

#     Fast risk при этом
#     не изменяется.
#     """

#     deep_job_id: str | None = None
#     source_record_id: str | None = None

#     with Session(
#         bind=bind
#     ) as database:

#         security_event = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         fast_job = database.get(
#             AnalysisJobRecord,
#             fast_job_id,
#         )

#         if (
#             security_event is None
#             or fast_job is None
#         ):
#             raise RuntimeError(
#                 "Не удалось получить данные "
#                 "для Automatic Deep Policy."
#             )

#         if (
#             fast_job.status != "completed"
#             or not fast_job.result_record_id
#         ):
#             return

#         source = database.get(
#             FileAnalysisRecord,
#             fast_job.result_record_id,
#         )

#         if source is None:
#             raise RuntimeError(
#                 "Результат PDF Fast "
#                 "не найден."
#             )

#         policy = (
#             evaluate_automatic_deep_policy(
#                 source
#             )
#         )

#         # =============================================
#         # Deep не требуется
#         # =============================================

#         if not policy.trigger:

#             if (
#                 not security_event.deep_triggered
#             ):
#                 security_event.deep_triggered = (
#                     False
#                 )

#                 security_event.deep_trigger_reasons = (
#                     []
#                 )

#                 database.commit()

#             _apply_messenger_decision_policy(
#                 database=database,

#                 security_event=security_event,

#                 pdf_fast_job=fast_job,

#                 pdf_source=source,
#             )

#             return

#         # =============================================
#         # Deep требуется
#         # =============================================

#         preparation = (
#             prepare_automatic_pdf_deep_job(
#                 database=database,
#                 fast_job_id=fast_job.id,
#             )
#         )

#         security_event.deep_triggered = True

#         security_event.deep_trigger_reasons = (
#             policy.reasons
#         )

#         if preparation.created:
#             security_event.processing_status = (
#                 "queued_deep"
#             )

#         database.commit()

#         deep_job_id = (
#             preparation.job_id
#         )

#         source_record_id = (
#             preparation.source_record_id
#         )

#         # Если Deep уже существует,
#         # повторно его не запускаем.
#         #
#         # Но Decision Policy всё равно
#         # можем рассчитать по уже
#         # существующему состоянию.
#         if not preparation.created:

#             _apply_messenger_decision_policy(
#                 database=database,

#                 security_event=security_event,

#                 pdf_fast_job=fast_job,

#                 pdf_source=source,
#             )

#             return

#     # =============================================
#     # Запуск существующего Deep worker
#     # =============================================

#     result = run_pdf_deep_job(
#         bind=bind,

#         job_id=deep_job_id,

#         raw_pdf=raw_pdf,

#         filename=filename,

#         source_record_id=(
#             source_record_id
#         ),
#     )

#     # =============================================
#     # Сохранение статуса события
#     # + Decision Policy
#     # =============================================

#     with Session(
#         bind=bind
#     ) as database:

#         security_event = database.get(
#             SecurityEventRecord,
#             security_event_id,
#         )

#         fast_job = database.get(
#             AnalysisJobRecord,
#             fast_job_id,
#         )

#         if (
#             security_event is None
#             or fast_job is None
#             or fast_job.result_record_id
#             is None
#         ):
#             return

#         source = database.get(
#             FileAnalysisRecord,
#             fast_job.result_record_id,
#         )

#         if source is None:
#             return

#         if result == "completed":

#             security_event.processing_status = (
#                 "deep_completed"
#             )

#             security_event.error_message = None

#         elif result == "failed":

#             # Ошибка Deep:
#             #
#             # НЕ означает HIGH phishing;
#             # НЕ удаляет Fast result.
#             security_event.processing_status = (
#                 "deep_failed"
#             )

#             security_event.error_message = (
#                 "Не удалось завершить "
#                 "автоматический Deep Analysis PDF."
#             )

#         database.commit()

#         _apply_messenger_decision_policy(
#             database=database,

#             security_event=security_event,

#             pdf_fast_job=fast_job,

#             pdf_source=source,

#             processing_failed=False,
#         )


# def run_automatic_messenger_pdf_job(
#     *,
#     bind,
#     security_event_id: str,
#     job_id: str,
#     artifact: dict,
# ) -> None:
#     """
#     Automatic Messenger PDF pipeline:

#     artifact resolution
#         ->
#     PDF Fast
#         ->
#     Automatic Deep Policy
#         ->
#     optional PDF Deep
#         ->
#     Decision Policy.

#     Raw PDF в БД не сохраняется.
#     """

#     try:

#         resolved = (
#             resolve_messenger_pdf_artifact(
#                 artifact=artifact
#             )
#         )

#         # =============================================
#         # Подготовка Security Event
#         # =============================================

#         with Session(
#             bind=bind
#         ) as database:

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             if security_event is None:
#                 raise RuntimeError(
#                     "SecurityEvent не найден."
#                 )

#             job = database.get(
#                 AnalysisJobRecord,
#                 job_id,
#             )

#             if job is None:
#                 raise RuntimeError(
#                     "AnalysisJob не найден."
#                 )

#             is_primary_file_job = (
#                 security_event
#                 .primary_analysis_job_id
#                 == job.id
#             )

#             if is_primary_file_job:

#                 security_event.processing_status = (
#                     "analyzing_fast"
#                 )

#                 database.commit()

#         # =============================================
#         # PDF Fast
#         # =============================================

#         run_pdf_fast_job(
#             bind=bind,

#             job_id=job_id,

#             raw_pdf=(
#                 resolved.raw_pdf
#             ),

#             filename=(
#                 resolved.filename
#             ),
#         )

#         fast_completed = False

#         # =============================================
#         # Перенос Fast result
#         # в SecurityEvent,
#         # если PDF является primary
#         # =============================================

#         with Session(
#             bind=bind
#         ) as database:

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             job = database.get(
#                 AnalysisJobRecord,
#                 job_id,
#             )

#             if (
#                 security_event is None
#                 or job is None
#             ):
#                 return

#             fast_completed = (
#                 job.status == "completed"
#             )

#             is_primary_file_job = (
#                 security_event
#                 .primary_analysis_job_id
#                 == job.id
#             )

#             if is_primary_file_job:

#                 if job.status == "completed":

#                     security_event.fast_risk_score = (
#                         job.result_score
#                     )

#                     security_event.fast_risk_level = (
#                         job.result_risk_level
#                     )

#                     security_event.processing_status = (
#                         "fast_completed"
#                     )

#                     security_event.error_message = None

#                     database.commit()

#                 elif job.status == "failed":

#                     security_event.processing_status = (
#                         "failed"
#                     )

#                     security_event.error_message = (
#                         "Не удалось завершить "
#                         "анализ PDF-вложения."
#                     )

#                     database.commit()

#         # =============================================
#         # Deep + Decision
#         # =============================================

#         if fast_completed:

#             _run_automatic_deep_if_required(
#                 bind=bind,

#                 security_event_id=(
#                     security_event_id
#                 ),

#                 fast_job_id=job_id,

#                 raw_pdf=(
#                     resolved.raw_pdf
#                 ),

#                 filename=(
#                     resolved.filename
#                 ),
#             )

#     except Exception:

#         logger.exception(
#             "Automatic Messenger PDF "
#             "analysis failed"
#         )

#         with Session(
#             bind=bind
#         ) as database:

#             try:

#                 mark_job_failed(
#                     database=database,

#                     job_id=job_id,

#                     public_message=(
#                         "Не удалось завершить "
#                         "автоматический анализ "
#                         "PDF-вложения."
#                     ),
#                 )

#             except Exception:

#                 logger.exception(
#                     "Could not mark Messenger "
#                     "PDF job as failed"
#                 )

#             security_event = database.get(
#                 SecurityEventRecord,
#                 security_event_id,
#             )

#             if (
#                 security_event is not None
#                 and security_event
#                 .primary_analysis_job_id
#                 == job_id
#             ):

#                 security_event.processing_status = (
#                     "failed"
#                 )

#                 security_event.error_message = (
#                     "Не удалось завершить "
#                     "анализ PDF-вложения."
#                 )

#                 security_event.decision = (
#                     "soc_review"
#                 )

#                 security_event.decision_reasons = [
#                     {
#                         "code": (
#                             "processing_error"
#                         ),

#                         "title": (
#                             "Автоматическая обработка "
#                             "завершилась технической ошибкой"
#                         ),
#                     }
#                 ]

#                 security_event.evaluated_at = (
#                     utc_now()
#                 )

#                 database.commit()

from __future__ import annotations

import logging

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
    utc_now,
)
from app.db.models.deep_document_analysis import (
    DeepDocumentAnalysisRecord,
)
from app.db.models.security_event import (
    SecurityEventRecord,
)
from app.intake.schemas import (
    ArtifactReference,
    NormalizedMessengerEvent,
)
from app.services.analysis_job_service import (
    create_analysis_job,
    mark_job_failed,
)
from app.services.automatic_deep_policy_service import (
    evaluate_automatic_deep_policy,
)
from app.services.automatic_messenger_analysis_job_service import (
    SYSTEM_AUTOMATION_OWNER_SESSION_ID,
)
from app.services.automatic_messenger_artifact_service import (
    resolve_messenger_document_artifact,
    resolve_messenger_pdf_artifact,
)
from app.services.automatic_pdf_deep_job_service import (
    prepare_automatic_file_deep_job,
    prepare_automatic_pdf_deep_job,
)
from app.services.decision_policy_service import (
    evaluate_decision_policy,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
    run_pdf_fast_job,
)
from app.services.pdf_deep_job_service import (
    run_file_deep_job,
    run_pdf_deep_job,
)


logger = logging.getLogger(
    "uvicorn.error"
)


SUPPORTED_DOCUMENT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


@dataclass(
    frozen=True
)
class AutomaticMessengerFileJobPreparation:

    job_id: str

    created: bool


AutomaticMessengerPdfJobPreparation = (
    AutomaticMessengerFileJobPreparation
)


def _find_document_artifact(
    event: NormalizedMessengerEvent,
) -> ArtifactReference:

    artifacts = [
        artifact

        for artifact
        in event.artifacts

        if artifact.type
        in SUPPORTED_DOCUMENT_TYPES
    ]

    if len(
        artifacts
    ) != 1:

        raise ValueError(
            "Automatic Messenger File Analysis "
            "ожидает ровно один документ "
            "PDF, DOCX или XLSX."
        )

    return artifacts[0]


def _find_pdf_artifact(
    event: NormalizedMessengerEvent,
) -> ArtifactReference:
    """
    Backward-compatible PDF helper.
    """

    pdf_artifacts = [
        artifact

        for artifact
        in event.artifacts

        if artifact.type == "pdf"
    ]

    if len(
        pdf_artifacts
    ) != 1:

        raise ValueError(
            "MSG-AUTO-B текущего прототипа "
            "ожидает ровно один PDF attachment."
        )

    return pdf_artifacts[0]


def _find_existing_file_job(
    *,
    database: Session,
    security_event: SecurityEventRecord,
) -> AnalysisJobRecord | None:

    primary_job_id = (
        security_event
        .primary_analysis_job_id
    )

    if primary_job_id is None:

        return None

    primary_job = database.get(
        AnalysisJobRecord,
        primary_job_id,
    )

    if primary_job is None:

        raise RuntimeError(
            "SecurityEvent ссылается "
            "на отсутствующий AnalysisJob."
        )

    if (
        primary_job.analysis_type
        == "file"

        and primary_job.mode
        == "automatic"
    ):

        return primary_job

    statement = (
        select(
            AnalysisJobRecord
        )
        .where(
            AnalysisJobRecord.parent_job_id
            == primary_job.id
        )
        .where(
            AnalysisJobRecord.analysis_type
            == "file"
        )
        .where(
            AnalysisJobRecord.mode
            == "automatic"
        )
        .order_by(
            AnalysisJobRecord.created_at
        )
    )

    return (
        database.execute(
            statement
        )
        .scalars()
        .first()
    )


def prepare_automatic_messenger_file_job(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    event: NormalizedMessengerEvent,
) -> AutomaticMessengerFileJobPreparation:

    if (
        security_event.channel
        != "corporate_messenger"
    ):

        raise ValueError(
            "SecurityEvent не является "
            "Messenger Event."
        )

    if (
        security_event.event_id
        != str(
            event.event_id
        )
    ):

        raise ValueError(
            "event_id не соответствует "
            "SecurityEvent."
        )

    if (
        security_event.routing_status
        != "analysis_required"
    ):

        raise ValueError(
            "File Fast разрешён только "
            "после analysis_required."
        )

    _find_document_artifact(
        event
    )

    existing = (
        _find_existing_file_job(
            database=database,

            security_event=(
                security_event
            ),
        )
    )

    if existing is not None:

        return (
            AutomaticMessengerFileJobPreparation(
                job_id=(
                    existing.id
                ),

                created=False,
            )
        )

    parent_job_id = (
        security_event
        .primary_analysis_job_id
    )

    job = create_analysis_job(
        database=database,

        owner_session_id=(
            SYSTEM_AUTOMATION_OWNER_SESSION_ID
        ),

        analysis_type="file",

        mode="automatic",

        parent_job_id=(
            parent_job_id
        ),
    )

    # Attachment-only:
    # File job становится primary.
    if (
        security_event
        .primary_analysis_job_id
        is None
    ):

        security_event.primary_analysis_job_id = (
            job.id
        )

        security_event.processing_status = (
            "queued_fast"
        )

        database.commit()

        database.refresh(
            security_event
        )

    return (
        AutomaticMessengerFileJobPreparation(
            job_id=(
                job.id
            ),

            created=True,
        )
    )


def prepare_automatic_messenger_pdf_job(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    event: NormalizedMessengerEvent,
) -> AutomaticMessengerFileJobPreparation:
    """
    Старое имя оставляем,
    но теперь entry point generic.
    """

    return (
        prepare_automatic_messenger_file_job(
            database=database,

            security_event=(
                security_event
            ),

            event=event,
        )
    )


def build_messenger_file_artifact_payload(
    event: NormalizedMessengerEvent,
) -> dict:

    artifact = (
        _find_document_artifact(
            event
        )
    )

    return {
        "artifact_id": str(
            artifact.artifact_id
        ),

        "type": (
            artifact.type
        ),

        "ref": (
            artifact.ref
        ),

        "filename": (
            artifact.filename
        ),

        "content_type": (
            artifact.content_type
        ),

        "sha256": (
            artifact.sha256
        ),

        "size_bytes": (
            artifact.size_bytes
        ),
    }


def build_messenger_pdf_artifact_payload(
    event: NormalizedMessengerEvent,
) -> dict:
    """
    Старое имя,
    generic behaviour.
    """

    return (
        build_messenger_file_artifact_payload(
            event
        )
    )


def _has_decisive_file_signal(
    source: FileAnalysisRecord,
) -> bool:

    return (
        int(
            source.structural_score
            or 0
        )
        >= 60

        or bool(
            source.has_javascript
        )

        or bool(
            source.has_launch_action
        )

        or int(
            source.url_score
            or 0
        )
        >= 60
    )


def _collect_fast_scores(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    file_job: AnalysisJobRecord,
) -> list[int]:

    scores: list[int] = []

    primary_job = None

    if (
        security_event
        .primary_analysis_job_id
    ):

        primary_job = database.get(
            AnalysisJobRecord,

            security_event
            .primary_analysis_job_id,
        )

    # Text + document.
    if (
        primary_job is not None

        and primary_job.id
        != file_job.id

        and primary_job.status
        == "completed"

        and primary_job.result_score
        is not None
    ):

        scores.append(
            int(
                primary_job
                .result_score
            )
        )

    if (
        file_job.status
        == "completed"

        and file_job.result_score
        is not None
    ):

        scores.append(
            int(
                file_job.result_score
            )
        )

    if (
        not scores

        and security_event
        .fast_risk_score
        is not None
    ):

        scores.append(
            int(
                security_event
                .fast_risk_score
            )
        )

    return scores


def _load_deep_decision(
    *,
    database: Session,
    deep_job: AnalysisJobRecord,
) -> str | None:

    if (
        not deep_job
        .result_record_id
    ):

        return None

    record = database.get(
        DeepDocumentAnalysisRecord,

        deep_job
        .result_record_id,
    )

    if record is None:

        return None

    if not record.decision:

        return None

    return (
        str(
            record.decision
        )
        .lower()
    )


def _apply_decision(
    *,
    security_event: SecurityEventRecord,
    fast_scores: list[int],
    decisive_fast_signal: bool,
    deep_triggered: bool,
    deep_status: str | None = None,
    deep_decision: str | None = None,
    processing_failed: bool = False,
) -> None:

    result = (
        evaluate_decision_policy(
            fast_scores=(
                fast_scores
            ),

            decisive_fast_signal=(
                decisive_fast_signal
            ),

            deep_triggered=(
                deep_triggered
            ),

            deep_status=(
                deep_status
            ),

            deep_decision=(
                deep_decision
            ),

            processing_failed=(
                processing_failed
            ),
        )
    )

    security_event.decision = (
        result.decision
    )

    security_event.decision_reasons = (
        result.reasons
    )

    security_event.evaluated_at = (
        utc_now()

        if result.decision
        is not None

        else None
    )


def _apply_processing_failure(
    *,
    security_event: SecurityEventRecord,
) -> None:

    _apply_decision(
        security_event=(
            security_event
        ),

        fast_scores=[],

        decisive_fast_signal=False,

        deep_triggered=False,

        processing_failed=True,
    )


def _apply_existing_or_finished_deep(
    *,
    database: Session,
    security_event: SecurityEventRecord,
    file_job: AnalysisJobRecord,
    source: FileAnalysisRecord,
    deep_job: AnalysisJobRecord,
) -> None:

    fast_scores = (
        _collect_fast_scores(
            database=database,

            security_event=(
                security_event
            ),

            file_job=(
                file_job
            ),
        )
    )

    decisive = (
        _has_decisive_file_signal(
            source
        )
    )

    if (
        deep_job.status
        == "completed"
    ):

        deep_decision = (
            _load_deep_decision(
                database=database,

                deep_job=(
                    deep_job
                ),
            )
        )

        security_event.processing_status = (
            "deep_completed"
        )

        security_event.error_message = None

        _apply_decision(
            security_event=(
                security_event
            ),

            fast_scores=(
                fast_scores
            ),

            decisive_fast_signal=(
                decisive
            ),

            deep_triggered=True,

            deep_status="completed",

            deep_decision=(
                deep_decision
            ),
        )

    elif (
        deep_job.status
        == "failed"
    ):

        security_event.processing_status = (
            "deep_failed"
        )

        security_event.error_message = (
            "Не удалось завершить "
            "автоматический Deep Analysis "
            "документа."
        )

        _apply_decision(
            security_event=(
                security_event
            ),

            fast_scores=(
                fast_scores
            ),

            decisive_fast_signal=(
                decisive
            ),

            deep_triggered=True,

            deep_status="failed",

            deep_decision=None,
        )

    else:

        security_event.processing_status = (
            "queued_deep"
        )

        security_event.error_message = None

        _apply_decision(
            security_event=(
                security_event
            ),

            fast_scores=(
                fast_scores
            ),

            decisive_fast_signal=(
                decisive
            ),

            deep_triggered=True,

            deep_status=(
                deep_job.status
            ),

            deep_decision=None,
        )


def _run_automatic_deep_if_required(
    *,
    bind,
    security_event_id: str,
    fast_job_id: str,
    raw_file: bytes,
    filename: str,
    detected_type: str,
) -> None:

    deep_job_id: str | None = None

    source_record_id: str | None = None

    with Session(
        bind=bind
    ) as database:

        security_event = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        fast_job = database.get(
            AnalysisJobRecord,
            fast_job_id,
        )

        if (
            security_event is None
            or fast_job is None
        ):

            raise RuntimeError(
                "Не удалось получить "
                "данные для Automatic "
                "Deep Policy."
            )

        if (
            fast_job.status
            != "completed"

            or not fast_job
            .result_record_id
        ):

            return

        source = database.get(
            FileAnalysisRecord,

            fast_job
            .result_record_id,
        )

        if (
            source is None

            or source.detected_type
            != detected_type
        ):

            raise RuntimeError(
                "Результат File Fast "
                "не найден или тип изменился."
            )

        policy = (
            evaluate_automatic_deep_policy(
                source
            )
        )

        fast_scores = (
            _collect_fast_scores(
                database=database,

                security_event=(
                    security_event
                ),

                file_job=(
                    fast_job
                ),
            )
        )

        decisive = (
            _has_decisive_file_signal(
                source
            )
        )

        # -------------------------------------
        # Deep не требуется.
        # -------------------------------------

        if not policy.trigger:

            if (
                not security_event
                .deep_triggered
            ):

                security_event.deep_triggered = (
                    False
                )

                security_event.deep_trigger_reasons = (
                    []
                )

            security_event.processing_status = (
                "fast_completed"
            )

            security_event.error_message = None

            _apply_decision(
                security_event=(
                    security_event
                ),

                fast_scores=(
                    fast_scores
                ),

                decisive_fast_signal=(
                    decisive
                ),

                deep_triggered=False,
            )

            database.commit()

            return

        # -------------------------------------
        # Deep требуется.
        # -------------------------------------

        if detected_type == "pdf":

            preparation = (
                prepare_automatic_pdf_deep_job(
                    database=database,

                    fast_job_id=(
                        fast_job.id
                    ),
                )
            )

        else:

            preparation = (
                prepare_automatic_file_deep_job(
                    database=database,

                    fast_job_id=(
                        fast_job.id
                    ),
                )
            )

        security_event.deep_triggered = True

        security_event.deep_trigger_reasons = (
            policy.reasons
        )

        deep_job_id = (
            preparation.job_id
        )

        source_record_id = (
            preparation
            .source_record_id
        )

        deep_job = database.get(
            AnalysisJobRecord,
            deep_job_id,
        )

        if deep_job is None:

            raise RuntimeError(
                "Deep job не найден "
                "после подготовки."
            )

        # Existing Deep:
        # повторно inference не запускаем.
        if not preparation.created:

            _apply_existing_or_finished_deep(
                database=database,

                security_event=(
                    security_event
                ),

                file_job=(
                    fast_job
                ),

                source=source,

                deep_job=(
                    deep_job
                ),
            )

            database.commit()

            return

        security_event.processing_status = (
            "queued_deep"
        )

        security_event.error_message = None

        _apply_decision(
            security_event=(
                security_event
            ),

            fast_scores=(
                fast_scores
            ),

            decisive_fast_signal=(
                decisive
            ),

            deep_triggered=True,

            deep_status="queued",
        )

        database.commit()

    # -----------------------------------------
    # Deep inference.
    # -----------------------------------------

    if detected_type == "pdf":

        result = run_pdf_deep_job(
            bind=bind,

            job_id=(
                deep_job_id
            ),

            raw_pdf=(
                raw_file
            ),

            filename=(
                filename
            ),

            source_record_id=(
                source_record_id
            ),
        )

    else:

        result = run_file_deep_job(
            bind=bind,

            job_id=(
                deep_job_id
            ),

            raw_file=(
                raw_file
            ),

            filename=(
                filename
            ),

            source_record_id=(
                source_record_id
            ),
        )

    with Session(
        bind=bind
    ) as database:

        security_event = database.get(
            SecurityEventRecord,
            security_event_id,
        )

        fast_job = database.get(
            AnalysisJobRecord,
            fast_job_id,
        )

        deep_job = database.get(
            AnalysisJobRecord,
            deep_job_id,
        )

        if (
            security_event is None
            or fast_job is None
            or deep_job is None
            or not fast_job
            .result_record_id
        ):

            return

        source = database.get(
            FileAnalysisRecord,

            fast_job
            .result_record_id,
        )

        if source is None:

            return

        if (
            result == "failed"

            and deep_job.status
            != "failed"
        ):

            deep_job.status = (
                "failed"
            )

        _apply_existing_or_finished_deep(
            database=database,

            security_event=(
                security_event
            ),

            file_job=(
                fast_job
            ),

            source=source,

            deep_job=(
                deep_job
            ),
        )

        database.commit()


def run_automatic_messenger_file_job(
    *,
    bind,
    security_event_id: str,
    job_id: str,
    artifact: dict,
) -> None:

    try:

        artifact_type = str(
            artifact.get(
                "type",
                "",
            )
        ).lower()

        # Старый PDF resolver/worker
        # намеренно продолжаем использовать,
        # чтобы PDF regression не ломался.
        if artifact_type == "pdf":

            legacy = (
                resolve_messenger_pdf_artifact(
                    artifact=artifact
                )
            )

            raw_file = (
                legacy.raw_pdf
            )

            filename = (
                legacy.filename
            )

            detected_type = (
                "pdf"
            )

        else:

            resolved = (
                resolve_messenger_document_artifact(
                    artifact=artifact
                )
            )

            raw_file = (
                resolved.raw_file
            )

            filename = (
                resolved.filename
            )

            detected_type = (
                resolved.detected_type
            )

        with Session(
            bind=bind
        ) as database:

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if security_event is None:

                raise RuntimeError(
                    "SecurityEvent не найден."
                )

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            if job is None:

                raise RuntimeError(
                    "AnalysisJob не найден."
                )

            is_primary_file_job = (
                security_event
                .primary_analysis_job_id
                == job.id
            )

            if is_primary_file_job:

                security_event.processing_status = (
                    "analyzing_fast"
                )

            # Пока attachment не закончен,
            # итоговый Decision события
            # ещё не сформирован.
            security_event.decision = None

            security_event.decision_reasons = (
                []
            )

            security_event.evaluated_at = None

            database.commit()

        # =====================================
        # FAST
        # =====================================

        if detected_type == "pdf":

            run_pdf_fast_job(
                bind=bind,

                job_id=(
                    job_id
                ),

                raw_pdf=(
                    raw_file
                ),

                filename=(
                    filename
                ),
            )

        else:

            run_file_fast_job(
                bind=bind,

                job_id=(
                    job_id
                ),

                raw_file=(
                    raw_file
                ),

                filename=(
                    filename
                ),
            )

        fast_completed = False

        with Session(
            bind=bind
        ) as database:

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            if (
                security_event is None
                or job is None
            ):

                return

            fast_completed = (
                job.status
                == "completed"
            )

            is_primary_file_job = (
                security_event
                .primary_analysis_job_id
                == job.id
            )

            if (
                job.status
                == "completed"
            ):

                # Если Text существует,
                # его score остаётся
                # SecurityEvent.fast_risk_score.
                #
                # File score хранится
                # в отдельном AnalysisJob.
                if is_primary_file_job:

                    security_event.fast_risk_score = (
                        job.result_score
                    )

                    security_event.fast_risk_level = (
                        job.result_risk_level
                    )

                security_event.processing_status = (
                    "fast_completed"
                )

                security_event.error_message = None

                database.commit()

            elif (
                job.status
                == "failed"
            ):

                security_event.processing_status = (
                    "failed"
                )

                security_event.error_message = (
                    "Не удалось завершить "
                    "анализ вложенного документа."
                )

                _apply_processing_failure(
                    security_event=(
                        security_event
                    )
                )

                database.commit()

        # =====================================
        # AUTO DEEP + DECISION
        # =====================================

        if fast_completed:

            _run_automatic_deep_if_required(
                bind=bind,

                security_event_id=(
                    security_event_id
                ),

                fast_job_id=(
                    job_id
                ),

                raw_file=(
                    raw_file
                ),

                filename=(
                    filename
                ),

                detected_type=(
                    detected_type
                ),
            )

    except Exception:

        logger.exception(
            "Automatic Messenger document "
            "analysis failed"
        )

        with Session(
            bind=bind
        ) as database:

            try:

                job = database.get(
                    AnalysisJobRecord,
                    job_id,
                )

                if (
                    job is not None
                    and job.status
                    != "completed"
                ):

                    mark_job_failed(
                        database=database,

                        job_id=(
                            job_id
                        ),

                        public_message=(
                            "Не удалось завершить "
                            "автоматический анализ "
                            "вложенного документа."
                        ),
                    )

            except Exception:

                logger.exception(
                    "Could not mark Messenger "
                    "File job as failed"
                )

            security_event = database.get(
                SecurityEventRecord,
                security_event_id,
            )

            if (
                security_event
                is not None
            ):

                security_event.processing_status = (
                    "failed"
                )

                security_event.error_message = (
                    "Не удалось завершить "
                    "анализ вложенного документа."
                )

                _apply_processing_failure(
                    security_event=(
                        security_event
                    )
                )

                database.commit()


def run_automatic_messenger_pdf_job(
    *,
    bind,
    security_event_id: str,
    job_id: str,
    artifact: dict,
) -> None:
    """
    Legacy Intake entry point.

    Теперь этот метод dispatch'ит:

        PDF
        DOCX
        XLSX
    """

    run_automatic_messenger_file_job(
        bind=bind,

        security_event_id=(
            security_event_id
        ),

        job_id=(
            job_id
        ),

        artifact=(
            artifact
        ),
    )