# # from __future__ import annotations

# # import hashlib
# # import hmac
# # import logging
# # import time

# # from collections import OrderedDict
# # from dataclasses import dataclass, replace
# # from threading import RLock, Timer
# # from typing import Callable

# # from sqlalchemy.orm import Session

# # from app.analyzers.file.inspector import (
# #     inspect_file,
# # )
# # from app.db.models.analysis import (
# #     AnalysisJobRecord,
# #     FileAnalysisRecord,
# # )
# # from app.services.file_analysis_job_service import (
# #     run_file_fast_job,
# #     run_pdf_fast_job,
# # )


# # logger = logging.getLogger(
# #     "uvicorn.error"
# # )


# # READY_TTL_SECONDS = 15 * 60
# # PENDING_TTL_SECONDS = 30 * 60

# # MAX_SOURCE_BYTES = 25 * 1024 * 1024
# # MAX_TOTAL_BYTES = 100 * 1024 * 1024
# # MAX_ENTRIES = 4


# # @dataclass(frozen=True)
# # class _Entry:
# #     owner_session_id: str
# #     file_sha256: str
# #     raw_file: bytes
# #     detected_type: str
# #     expires_at: float
# #     ready: bool = False


# # class DocumentDeepHandoffStore:
# #     """
# #     Ограниченный in-memory handoff
# #     для PDF / DOCX / XLSX.

# #     Исходный документ никогда не
# #     записывается этим сервисом в БД
# #     или файловую систему.
# #     """

# #     def __init__(
# #         self,
# #         *,
# #         ttl_seconds: int = READY_TTL_SECONDS,
# #         pending_ttl_seconds: int = PENDING_TTL_SECONDS,
# #         max_total_bytes: int = MAX_TOTAL_BYTES,
# #         max_entries: int = MAX_ENTRIES,
# #         clock: Callable[[], float] = time.monotonic,
# #         schedule_cleanup: bool = True,
# #     ):
# #         self._ttl = ttl_seconds
# #         self._pending_ttl = pending_ttl_seconds
# #         self._max_bytes = max_total_bytes
# #         self._max_entries = max_entries
# #         self._clock = clock
# #         self._schedule_cleanup_enabled = (
# #             schedule_cleanup
# #         )

# #         self._entries: OrderedDict[
# #             str,
# #             _Entry,
# #         ] = OrderedDict()

# #         self._total_bytes = 0
# #         self._lock = RLock()

# #     def _schedule_cleanup(
# #         self,
# #         delay: float,
# #     ) -> None:

# #         if not self._schedule_cleanup_enabled:
# #             return

# #         timer = Timer(
# #             delay,
# #             self._expire,
# #         )

# #         timer.daemon = True
# #         timer.start()

# #     def _expire(self) -> None:

# #         with self._lock:
# #             self._prune()

# #     def _remove(
# #         self,
# #         job_id: str,
# #     ) -> None:

# #         old = self._entries.pop(
# #             job_id,
# #             None,
# #         )

# #         if old is not None:
# #             self._total_bytes -= len(
# #                 old.raw_file
# #             )

# #     def _prune(self) -> None:

# #         now = self._clock()

# #         for job_id, entry in list(
# #             self._entries.items()
# #         ):
# #             if entry.expires_at <= now:
# #                 self._remove(
# #                     job_id
# #                 )

# #     def offer(
# #         self,
# #         *,
# #         job_id: str,
# #         owner_session_id: str,
# #         file_sha256: str,
# #         raw_file: bytes | None = None,
# #         raw_pdf: bytes | None = None,
# #         detected_type: str | None = None,
# #     ) -> bool:
# #         """
# #         Поддерживает новый generic API:

# #             raw_file=..., detected_type=...

# #         и прежний PDF API:

# #             raw_pdf=...

# #         Старые PDF tests и callers
# #         остаются совместимыми.
# #         """

# #         if raw_file is None:
# #             raw_file = raw_pdf

# #         if detected_type is None:
# #             detected_type = "pdf"

# #         if (
# #             not isinstance(
# #                 raw_file,
# #                 bytes,
# #             )
# #             or not 0
# #             < len(
# #                 raw_file
# #             )
# #             <= MAX_SOURCE_BYTES
# #         ):
# #             return False

# #         if detected_type not in {
# #             "pdf",
# #             "docx",
# #             "xlsx",
# #         }:
# #             return False

# #         actual_sha256 = (
# #             hashlib.sha256(
# #                 raw_file
# #             )
# #             .hexdigest()
# #         )

# #         if not hmac.compare_digest(
# #             actual_sha256,
# #             file_sha256.lower(),
# #         ):
# #             return False

# #         with self._lock:

# #             self._prune()
# #             self._remove(
# #                 job_id
# #             )

# #             if (
# #                 len(
# #                     raw_file
# #                 )
# #                 > self._max_bytes
# #                 or self._max_entries
# #                 < 1
# #             ):
# #                 return False

# #             while self._entries and (
# #                 len(
# #                     self._entries
# #                 )
# #                 >= self._max_entries
# #                 or self._total_bytes
# #                 + len(
# #                     raw_file
# #                 )
# #                 > self._max_bytes
# #             ):
# #                 self._remove(
# #                     next(
# #                         iter(
# #                             self._entries
# #                         )
# #                     )
# #                 )

# #             self._entries[
# #                 job_id
# #             ] = _Entry(
# #                 owner_session_id=(
# #                     owner_session_id
# #                 ),

# #                 file_sha256=(
# #                     file_sha256.lower()
# #                 ),

# #                 raw_file=raw_file,

# #                 detected_type=(
# #                     detected_type
# #                 ),

# #                 expires_at=(
# #                     self._clock()
# #                     + self._pending_ttl
# #                 ),
# #             )

# #             self._total_bytes += len(
# #                 raw_file
# #             )

# #             self._schedule_cleanup(
# #                 self._pending_ttl
# #             )

# #             return True

# #     def activate(
# #         self,
# #         *,
# #         job_id: str,
# #         owner_session_id: str,
# #         file_sha256: str,
# #         detected_type: str | None = None,
# #     ) -> bool:

# #         with self._lock:

# #             self._prune()

# #             entry = (
# #                 self._entries.get(
# #                     job_id
# #                 )
# #             )

# #             if (
# #                 entry is None
# #                 or entry.owner_session_id
# #                 != owner_session_id
# #                 or (
# #                     detected_type is not None
# #                     and entry.detected_type
# #                     != detected_type
# #                 )
# #                 or not hmac.compare_digest(
# #                     entry.file_sha256,
# #                     file_sha256.lower(),
# #                 )
# #             ):
# #                 return False

# #             self._entries[
# #                 job_id
# #             ] = replace(
# #                 entry,

# #                 ready=True,

# #                 expires_at=(
# #                     self._clock()
# #                     + self._ttl
# #                 ),
# #             )

# #             self._entries.move_to_end(
# #                 job_id
# #             )

# #             self._schedule_cleanup(
# #                 self._ttl
# #             )

# #             return True

# #     def discard(
# #         self,
# #         job_id: str,
# #     ) -> None:

# #         with self._lock:
# #             self._remove(
# #                 job_id
# #             )

# #     def lookup(
# #         self,
# #         *,
# #         job_id: str,
# #         owner_session_id: str,
# #         file_sha256: str,
# #         size_bytes: int,
# #         detected_type: str | None = None,
# #     ) -> tuple[
# #         str,
# #         float | None,
# #     ]:

# #         with self._lock:

# #             self._prune()

# #             entry = (
# #                 self._entries.get(
# #                     job_id
# #                 )
# #             )

# #             valid_type = (
# #                 detected_type is None
# #                 or entry is not None
# #                 and entry.detected_type
# #                 == detected_type
# #             )

# #             if (
# #                 entry is None
# #                 or entry.owner_session_id
# #                 != owner_session_id
# #                 or entry.file_sha256
# #                 != file_sha256.lower()
# #                 or len(
# #                     entry.raw_file
# #                 )
# #                 != size_bytes
# #                 or not valid_type
# #             ):
# #                 return (
# #                     "missing",
# #                     None,
# #                 )

# #             state = (
# #                 "ready"
# #                 if entry.ready
# #                 else "pending"
# #             )

# #             remaining = (
# #                 entry.expires_at
# #                 - self._clock()
# #             )

# #             return (
# #                 state,
# #                 remaining,
# #             )

# #     def peek(
# #         self,
# #         *,
# #         job_id: str,
# #         owner_session_id: str,
# #         file_sha256: str,
# #         size_bytes: int,
# #         detected_type: str | None = None,
# #     ) -> bytes | None:

# #         with self._lock:

# #             state, _ = self.lookup(
# #                 job_id=job_id,

# #                 owner_session_id=(
# #                     owner_session_id
# #                 ),

# #                 file_sha256=(
# #                     file_sha256
# #                 ),

# #                 size_bytes=(
# #                     size_bytes
# #                 ),

# #                 detected_type=(
# #                     detected_type
# #                 ),
# #             )

# #             if state != "ready":
# #                 return None

# #             return self._entries[
# #                 job_id
# #             ].raw_file

# #     def consume(
# #         self,
# #         *,
# #         job_id: str,
# #         owner_session_id: str,
# #         file_sha256: str,
# #         size_bytes: int,
# #         detected_type: str | None = None,
# #     ) -> None:

# #         with self._lock:

# #             state, _ = self.lookup(
# #                 job_id=job_id,

# #                 owner_session_id=(
# #                     owner_session_id
# #                 ),

# #                 file_sha256=(
# #                     file_sha256
# #                 ),

# #                 size_bytes=(
# #                     size_bytes
# #                 ),

# #                 detected_type=(
# #                     detected_type
# #                 ),
# #             )

# #             if state == "ready":
# #                 self._remove(
# #                     job_id
# #                 )


# # # Одна и та же generic cache используется
# # # для PDF / DOCX / XLSX.
# # #
# # # Старое имя оставлено главным alias,
# # # потому что существующие regression tests
# # # monkeypatch именно pdf_deep_handoff_store.
# # pdf_deep_handoff_store = (
# #     DocumentDeepHandoffStore()
# # )

# # document_deep_handoff_store = (
# #     pdf_deep_handoff_store
# # )

# # # Backward compatibility:
# # PdfDeepHandoffStore = (
# #     DocumentDeepHandoffStore
# # )


# # def run_file_fast_job_with_handoff(
# #     *,
# #     bind,
# #     job_id: str,
# #     raw_file: bytes,
# #     filename: str,
# #     fast_runner=None,
# # ) -> None:
# #     """
# #     Выполняет Fast для PDF/DOCX/XLSX
# #     и временно делает тот же документ
# #     доступным для ручного Deep.
# #     """

# #     store = (
# #         pdf_deep_handoff_store
# #     )

# #     owner = None
# #     fast_returned = False
# #     detected_type = None

# #     digest = (
# #         hashlib.sha256(
# #             raw_file
# #         )
# #         .hexdigest()
# #     )

# #     try:

# #         inspection = inspect_file(
# #             raw_file=raw_file,
# #             filename=filename,
# #         )

# #         detected_type = (
# #             inspection.detected_type
# #         )

# #         with Session(
# #             bind=bind
# #         ) as database:

# #             job = database.get(
# #                 AnalysisJobRecord,
# #                 job_id,
# #             )

# #             if (
# #                 job is not None
# #                 and job.analysis_type
# #                 == "file"
# #                 and job.mode
# #                 == "fast"
# #             ):
# #                 owner = (
# #                     job.owner_session_id
# #                 )

# #                 store.offer(
# #                     job_id=job_id,

# #                     owner_session_id=(
# #                         owner
# #                     ),

# #                     raw_file=(
# #                         raw_file
# #                     ),

# #                     file_sha256=(
# #                         digest
# #                     ),

# #                     detected_type=(
# #                         detected_type
# #                     ),
# #                 )

# #     except Exception as error:

# #         logger.warning(
# #             "Document Deep handoff "
# #             "preparation failed: %s",
# #             type(
# #                 error
# #             ).__name__,
# #         )

# #     try:

# #         runner = (
# #             fast_runner
# #             or run_file_fast_job
# #         )

# #         runner(
# #             bind=bind,
# #             job_id=job_id,
# #             raw_file=raw_file,
# #             filename=filename,
# #         )

# #         fast_returned = True

# #     finally:

# #         try:

# #             if (
# #                 owner is None
# #                 or detected_type is None
# #                 or not fast_returned
# #             ):
# #                 store.discard(
# #                     job_id
# #                 )

# #             else:

# #                 with Session(
# #                     bind=bind
# #                 ) as database:

# #                     job = database.get(
# #                         AnalysisJobRecord,
# #                         job_id,
# #                     )

# #                     source = (
# #                         database.get(
# #                             FileAnalysisRecord,
# #                             job.result_record_id,
# #                         )
# #                         if (
# #                             job
# #                             and job.result_record_id
# #                         )
# #                         else None
# #                     )

# #                     valid = (
# #                         job is not None
# #                         and job.status
# #                         == "completed"
# #                         and job.mode
# #                         == "fast"
# #                         and job.owner_session_id
# #                         == owner
# #                         and source is not None
# #                         and source.detected_type
# #                         == detected_type
# #                         and source.size_bytes
# #                         == len(
# #                             raw_file
# #                         )
# #                         and hmac.compare_digest(
# #                             source.file_sha256.lower(),
# #                             digest,
# #                         )
# #                     )

# #                     if valid:

# #                         store.activate(
# #                             job_id=job_id,

# #                             owner_session_id=(
# #                                 owner
# #                             ),

# #                             file_sha256=(
# #                                 digest
# #                             ),

# #                             detected_type=(
# #                                 detected_type
# #                             ),
# #                         )

# #                     else:
# #                         store.discard(
# #                             job_id
# #                         )

# #         except Exception as error:

# #             store.discard(
# #                 job_id
# #             )

# #             logger.warning(
# #                 "Document Deep handoff "
# #                 "completion failed: %s",
# #                 type(
# #                     error
# #                 ).__name__,
# #             )


# # def run_pdf_fast_job_with_handoff(
# #     *,
# #     bind,
# #     job_id: str,
# #     raw_pdf: bytes,
# #     filename: str,
# #     fast_runner=None,
# # ) -> None:
# #     """
# #     Backward-compatible PDF wrapper.
# #     """

# #     runner = (
# #         fast_runner
# #         or run_pdf_fast_job
# #     )

# #     def adapter(
# #         *,
# #         bind,
# #         job_id: str,
# #         raw_file: bytes,
# #         filename: str,
# #     ) -> None:

# #         runner(
# #             bind=bind,
# #             job_id=job_id,
# #             raw_pdf=raw_file,
# #             filename=filename,
# #         )

# #     run_file_fast_job_with_handoff(
# #         bind=bind,
# #         job_id=job_id,
# #         raw_file=raw_pdf,
# #         filename=filename,
# #         fast_runner=adapter,
# #     )

# from __future__ import annotations

# import hmac

# from collections import OrderedDict
# from dataclasses import dataclass
# from threading import Lock


# MAX_SOURCE_BYTES = (
#     25
#     * 1024
#     * 1024
# )

# MAX_TOTAL_BYTES = (
#     100
#     * 1024
#     * 1024
# )

# MAX_ENTRIES = 4


# SUPPORTED_TYPES = {
#     "pdf",
#     "docx",
#     "xlsx",
# }


# @dataclass
# class StoredDeepSource:

#     job_id: str

#     owner_session_id: str

#     file_sha256: str

#     detected_type: str

#     raw_file: bytes

#     size_bytes: int

#     state: str = "ready"


# class DocumentDeepHandoffStore:
#     """
#     In-memory handoff для manual Deep.

#     ВАЖНО:
#     - больше нет TTL на 15/30 минут;
#     - источник хранится до:
#         1) использования;
#         2) явного discard();
#         3) вытеснения по bounded-memory policy;
#         4) перезапуска процесса.

#     Это делает поведение удобнее для demo,
#     ручной проверки и защиты проекта.

#     Store остаётся bounded:
#     - не более MAX_ENTRIES записей;
#     - не более MAX_TOTAL_BYTES суммарно;
#     - не более MAX_SOURCE_BYTES на один файл.
#     """

#     def __init__(
#         self,
#     ) -> None:

#         self._entries: OrderedDict[
#             str,
#             StoredDeepSource,
#         ] = OrderedDict()

#         self._total_bytes = 0

#         self._lock = Lock()

#     def _touch(
#         self,
#         job_id: str,
#     ) -> None:

#         if job_id in self._entries:

#             self._entries.move_to_end(
#                 job_id
#             )

#     def _drop(
#         self,
#         job_id: str,
#     ) -> None:

#         entry = self._entries.pop(
#             job_id,
#             None,
#         )

#         if entry is not None:

#             self._total_bytes = max(
#                 0,
#                 self._total_bytes
#                 - entry.size_bytes,
#             )

#     def _evict_if_needed(
#         self,
#         incoming_size: int,
#         protected_job_id: str | None = None,
#     ) -> None:
#         """
#         Вытесняет oldest entries,
#         пока новое содержимое не поместится
#         в лимиты entries / total bytes.
#         """

#         while (
#             self._entries
#             and (
#                 len(
#                     self._entries
#                 )
#                 >= MAX_ENTRIES
#                 or (
#                     self._total_bytes
#                     + incoming_size
#                     > MAX_TOTAL_BYTES
#                 )
#             )
#         ):

#             oldest_job_id = next(
#                 iter(
#                     self._entries
#                 )
#             )

#             if (
#                 protected_job_id
#                 is not None
#                 and oldest_job_id
#                 == protected_job_id
#             ):

#                 break

#             self._drop(
#                 oldest_job_id
#             )

#     def offer(
#         self,
#         *,
#         job_id: str,
#         owner_session_id: str,
#         file_sha256: str,
#         raw_file: bytes | None = None,
#         raw_pdf: bytes | None = None,
#         detected_type: str | None = None,
#     ) -> bool:
#         """
#         Поддерживает:
#         - новый generic API: raw_file=..., detected_type=...
#         - старый PDF API: raw_pdf=...

#         Возвращает True, если источник сохранён.
#         """

#         if raw_file is None:

#             raw_file = raw_pdf

#         if detected_type is None:

#             detected_type = "pdf"

#         if (
#             not job_id
#             or not owner_session_id
#             or not file_sha256
#         ):

#             return False

#         if (
#             not isinstance(
#                 raw_file,
#                 bytes,
#             )
#             or not raw_file
#         ):

#             return False

#         if (
#             len(
#                 raw_file
#             )
#             > MAX_SOURCE_BYTES
#         ):

#             return False

#         if detected_type not in SUPPORTED_TYPES:

#             return False

#         with self._lock:

#             existing = self._entries.get(
#                 job_id
#             )

#             if existing is not None:

#                 self._drop(
#                     job_id
#                 )

#             self._evict_if_needed(
#                 incoming_size=len(
#                     raw_file
#                 ),
#                 protected_job_id=job_id,
#             )

#             # Если даже после eviction
#             # новый файл не помещается
#             # в общий бюджет памяти,
#             # не сохраняем.
#             if (
#                 self._total_bytes
#                 + len(
#                     raw_file
#                 )
#                 > MAX_TOTAL_BYTES
#             ):

#                 return False

#             self._entries[
#                 job_id
#             ] = StoredDeepSource(
#                 job_id=job_id,

#                 owner_session_id=(
#                     owner_session_id
#                 ),

#                 file_sha256=(
#                     file_sha256
#                 ),

#                 detected_type=(
#                     detected_type
#                 ),

#                 raw_file=raw_file,

#                 size_bytes=len(
#                     raw_file
#                 ),

#                 state="ready",
#             )

#             self._total_bytes += len(
#                 raw_file
#             )

#             self._touch(
#                 job_id
#             )

#         return True

#     def activate(
#         self,
#         *,
#         job_id: str,
#         owner_session_id: str,
#         file_sha256: str,
#         detected_type: str | None = None,
#     ) -> bool:
#         """
#         Backward-compatible API.

#         Раньше handoff мог переходить
#         из pending в ready по TTL-driven flow.
#         Теперь TTL нет и offer()
#         сразу сохраняет ready-source.

#         Поэтому activate() просто
#         проверяет, что источник существует
#         и принадлежит тому же владельцу /
#         hash / типу.
#         """

#         with self._lock:

#             entry = self._entries.get(
#                 job_id
#             )

#             if entry is None:

#                 return False

#             if (
#                 entry.owner_session_id
#                 != owner_session_id
#             ):

#                 return False

#             if not hmac.compare_digest(
#                 entry.file_sha256.lower(),
#                 file_sha256.lower(),
#             ):

#                 return False

#             if (
#                 detected_type
#                 is not None
#                 and entry.detected_type
#                 != detected_type
#             ):

#                 return False

#             entry.state = "ready"

#             self._touch(
#                 job_id
#             )

#             return True

#     def lookup(
#         self,
#         *,
#         job_id: str,
#         owner_session_id: str,
#         file_sha256: str,
#         size_bytes: int,
#         detected_type: str,
#     ) -> tuple[
#         str,
#         int | None,
#     ]:
#         """
#         Возвращает:
#         - ("ready", None)
#         - ("missing", None)

#         remaining_seconds больше не используется,
#         потому что TTL убран.
#         """

#         with self._lock:

#             entry = self._entries.get(
#                 job_id
#             )

#             if entry is None:

#                 return (
#                     "missing",
#                     None,
#                 )

#             if (
#                 entry.owner_session_id
#                 != owner_session_id
#             ):

#                 return (
#                     "missing",
#                     None,
#                 )

#             if (
#                 entry.detected_type
#                 != detected_type
#             ):

#                 return (
#                     "missing",
#                     None,
#                 )

#             if (
#                 entry.size_bytes
#                 != size_bytes
#             ):

#                 return (
#                     "missing",
#                     None,
#                 )

#             if not hmac.compare_digest(
#                 entry.file_sha256.lower(),
#                 file_sha256.lower(),
#             ):

#                 return (
#                     "missing",
#                     None,
#                 )

#             self._touch(
#                 job_id
#             )

#             return (
#                 entry.state,
#                 None,
#             )

#     def peek(
#         self,
#         *,
#         job_id: str,
#         owner_session_id: str,
#         file_sha256: str,
#         size_bytes: int,
#         detected_type: str,
#     ) -> bytes | None:

#         with self._lock:

#             entry = self._entries.get(
#                 job_id
#             )

#             if entry is None:

#                 return None

#             if (
#                 entry.owner_session_id
#                 != owner_session_id
#             ):

#                 return None

#             if (
#                 entry.detected_type
#                 != detected_type
#             ):

#                 return None

#             if (
#                 entry.size_bytes
#                 != size_bytes
#             ):

#                 return None

#             if not hmac.compare_digest(
#                 entry.file_sha256.lower(),
#                 file_sha256.lower(),
#             ):

#                 return None

#             if entry.state != "ready":

#                 return None

#             self._touch(
#                 job_id
#             )

#             return entry.raw_file

#     def discard(
#         self,
#         job_id: str,
#     ) -> None:

#         with self._lock:

#             self._drop(
#                 job_id
#             )

#     def clear(
#         self,
#     ) -> None:

#         with self._lock:

#             self._entries.clear()

#             self._total_bytes = 0


# # Одна и та же generic cache используется
# # для PDF / DOCX / XLSX.
# #
# # Старое имя оставляем главным alias,
# # потому что существующие regression tests
# # monkeypatch именно pdf_deep_handoff_store.
# pdf_deep_handoff_store = (
#     DocumentDeepHandoffStore()
# )

# document_deep_handoff_store = (
#     pdf_deep_handoff_store
# )

# # Backward compatibility:
# PdfDeepHandoffStore = (
#     DocumentDeepHandoffStore
# )

from __future__ import annotations

import hashlib
import hmac
import logging

from collections import OrderedDict
from dataclasses import dataclass, replace
from threading import RLock
from typing import Callable

from sqlalchemy.orm import Session

from app.analyzers.file.inspector import (
    inspect_file,
)
from app.db.models.analysis import (
    AnalysisJobRecord,
    FileAnalysisRecord,
)
from app.services.file_analysis_job_service import (
    run_file_fast_job,
    run_pdf_fast_job,
)


logger = logging.getLogger(
    "uvicorn.error"
)


# ---------------------------------------------------------
# Manual Deep handoff.
#
# Раньше здесь были:
#
# READY_TTL_SECONDS = 15 минут
# PENDING_TTL_SECONDS = 30 минут
#
# Теперь временного ограничения НЕТ.
#
# Источник остаётся в памяти до:
# - запуска Deep / consume();
# - явного discard();
# - вытеснения bounded-cache;
# - перезапуска приложения.
#
# Старые константы и параметры конструктора
# сохраняются только для backward compatibility.
# ---------------------------------------------------------

READY_TTL_SECONDS = 15 * 60
PENDING_TTL_SECONDS = 30 * 60


MAX_SOURCE_BYTES = (
    25
    * 1024
    * 1024
)

MAX_TOTAL_BYTES = (
    100
    * 1024
    * 1024
)

MAX_ENTRIES = 4


SUPPORTED_DOCUMENT_TYPES = {
    "pdf",
    "docx",
    "xlsx",
}


@dataclass(
    frozen=True
)
class _Entry:

    owner_session_id: str

    file_sha256: str

    raw_file: bytes

    detected_type: str

    ready: bool = False


class DocumentDeepHandoffStore:
    """
    Ограниченный in-memory handoff
    для ручного Deep Analysis.

    Поддерживаются:

        PDF
        DOCX
        XLSX

    Временного TTL больше нет.

    Pending:
        Fast ещё выполняется.
        Байты нельзя получить через peek().

    Ready:
        Fast успешно завершён.
        Документ можно использовать для Deep.

    Ограничение памяти сохраняется:

        MAX_SOURCE_BYTES
        MAX_TOTAL_BYTES
        MAX_ENTRIES

    Сам сервис не записывает raw bytes
    документа в БД или файловую систему.
    """

    def __init__(
        self,
        *,
        ttl_seconds: int = READY_TTL_SECONDS,
        pending_ttl_seconds: int = PENDING_TTL_SECONDS,
        max_total_bytes: int = MAX_TOTAL_BYTES,
        max_entries: int = MAX_ENTRIES,
        clock: Callable[
            [],
            float,
        ]
        | None = None,
        schedule_cleanup: bool = True,
    ):
        """
        ttl_seconds,
        pending_ttl_seconds,
        clock,
        schedule_cleanup

        оставлены только ради совместимости
        со старым API и regression tests.

        Они больше НЕ определяют срок жизни
        handoff source.
        """

        # Legacy compatibility.
        self._legacy_ttl_seconds = (
            ttl_seconds
        )

        self._legacy_pending_ttl_seconds = (
            pending_ttl_seconds
        )

        self._legacy_clock = clock

        self._legacy_schedule_cleanup = (
            schedule_cleanup
        )

        self._max_bytes = (
            max_total_bytes
        )

        self._max_entries = (
            max_entries
        )

        self._entries: OrderedDict[
            str,
            _Entry,
        ] = OrderedDict()

        self._total_bytes = 0

        self._lock = RLock()

    def _remove(
        self,
        job_id: str,
    ) -> None:

        old = self._entries.pop(
            job_id,
            None,
        )

        if old is not None:

            self._total_bytes -= len(
                old.raw_file
            )

            if self._total_bytes < 0:

                self._total_bytes = 0

    def _touch(
        self,
        job_id: str,
    ) -> None:

        if job_id in self._entries:

            self._entries.move_to_end(
                job_id
            )

    def _make_room(
        self,
        *,
        incoming_size: int,
    ) -> None:
        """
        LRU/FIFO-like bounded cache.

        Самые старые источники удаляются,
        пока новый документ не помещается
        по количеству и памяти.
        """

        while (
            self._entries
            and (
                len(
                    self._entries
                )
                >= self._max_entries

                or (
                    self._total_bytes
                    + incoming_size
                    > self._max_bytes
                )
            )
        ):

            oldest_job_id = next(
                iter(
                    self._entries
                )
            )

            self._remove(
                oldest_job_id
            )

    def offer(
        self,
        *,
        job_id: str,
        owner_session_id: str,
        file_sha256: str,
        raw_file: bytes | None = None,
        raw_pdf: bytes | None = None,
        detected_type: str | None = None,
    ) -> bool:
        """
        Регистрирует источник перед Fast.

        Новый API:

            raw_file=...
            detected_type=...

        Старый PDF API:

            raw_pdf=...

        Пока activate() не вызван,
        источник находится в состоянии
        pending и Deep его не получит.
        """

        if raw_file is None:

            raw_file = raw_pdf

        if detected_type is None:

            detected_type = "pdf"

        if (
            not isinstance(
                raw_file,
                bytes,
            )

            or not raw_file

            or len(
                raw_file
            )
            > MAX_SOURCE_BYTES
        ):

            return False

        if (
            detected_type
            not in SUPPORTED_DOCUMENT_TYPES
        ):

            return False

        actual_sha256 = (
            hashlib.sha256(
                raw_file
            )
            .hexdigest()
        )

        if not hmac.compare_digest(
            actual_sha256,
            file_sha256.lower(),
        ):

            return False

        with self._lock:

            self._remove(
                job_id
            )

            if (
                self._max_entries
                < 1

                or len(
                    raw_file
                )
                > self._max_bytes
            ):

                return False

            self._make_room(
                incoming_size=len(
                    raw_file
                )
            )

            if (
                len(
                    self._entries
                )
                >= self._max_entries

                or self._total_bytes
                + len(
                    raw_file
                )
                > self._max_bytes
            ):

                return False

            self._entries[
                job_id
            ] = _Entry(
                owner_session_id=(
                    owner_session_id
                ),

                file_sha256=(
                    file_sha256.lower()
                ),

                raw_file=(
                    raw_file
                ),

                detected_type=(
                    detected_type
                ),

                ready=False,
            )

            self._total_bytes += len(
                raw_file
            )

            self._touch(
                job_id
            )

            return True

    def activate(
        self,
        *,
        job_id: str,
        owner_session_id: str,
        file_sha256: str,
        detected_type: str | None = None,
    ) -> bool:
        """
        Делает источник доступным
        только после успешного Fast.

        Временного срока действия
        после activate() больше нет.
        """

        with self._lock:

            entry = self._entries.get(
                job_id
            )

            if entry is None:

                return False

            if (
                entry.owner_session_id
                != owner_session_id
            ):

                return False

            if not hmac.compare_digest(
                entry.file_sha256,
                file_sha256.lower(),
            ):

                return False

            if (
                detected_type
                is not None

                and entry.detected_type
                != detected_type
            ):

                return False

            self._entries[
                job_id
            ] = replace(
                entry,
                ready=True,
            )

            self._touch(
                job_id
            )

            return True

    def discard(
        self,
        job_id: str,
    ) -> None:

        with self._lock:

            self._remove(
                job_id
            )

    def lookup(
        self,
        *,
        job_id: str,
        owner_session_id: str,
        file_sha256: str,
        size_bytes: int,
        detected_type: str | None = None,
    ) -> tuple[
        str,
        float | None,
    ]:
        """
        Возвращает:

            ("pending", None)
            ("ready", None)
            ("missing", None)

        Второе значение раньше содержало
        remaining TTL seconds.

        Теперь всегда None,
        потому что временного ограничения нет.
        """

        with self._lock:

            entry = self._entries.get(
                job_id
            )

            if entry is None:

                return (
                    "missing",
                    None,
                )

            if (
                entry.owner_session_id
                != owner_session_id
            ):

                return (
                    "missing",
                    None,
                )

            if (
                entry.file_sha256
                != file_sha256.lower()
            ):

                return (
                    "missing",
                    None,
                )

            if (
                len(
                    entry.raw_file
                )
                != size_bytes
            ):

                return (
                    "missing",
                    None,
                )

            if (
                detected_type
                is not None

                and entry.detected_type
                != detected_type
            ):

                return (
                    "missing",
                    None,
                )

            self._touch(
                job_id
            )

            return (
                (
                    "ready"
                    if entry.ready
                    else "pending"
                ),
                None,
            )

    def peek(
        self,
        *,
        job_id: str,
        owner_session_id: str,
        file_sha256: str,
        size_bytes: int,
        detected_type: str | None = None,
    ) -> bytes | None:
        """
        Возвращает raw bytes только:

        - правильному владельцу;
        - правильному SHA;
        - правильному типу;
        - после успешного Fast.
        """

        with self._lock:

            state, _ = self.lookup(
                job_id=job_id,

                owner_session_id=(
                    owner_session_id
                ),

                file_sha256=(
                    file_sha256
                ),

                size_bytes=(
                    size_bytes
                ),

                detected_type=(
                    detected_type
                ),
            )

            if state != "ready":

                return None

            entry = self._entries.get(
                job_id
            )

            if entry is None:

                return None

            self._touch(
                job_id
            )

            return entry.raw_file

    def consume(
        self,
        *,
        job_id: str,
        owner_session_id: str,
        file_sha256: str,
        size_bytes: int,
        detected_type: str | None = None,
    ) -> None:
        """
        Удаляет источник после передачи
        в Deep Analysis.
        """

        with self._lock:

            state, _ = self.lookup(
                job_id=job_id,

                owner_session_id=(
                    owner_session_id
                ),

                file_sha256=(
                    file_sha256
                ),

                size_bytes=(
                    size_bytes
                ),

                detected_type=(
                    detected_type
                ),
            )

            if state == "ready":

                self._remove(
                    job_id
                )

    def clear(
        self,
    ) -> None:

        with self._lock:

            self._entries.clear()

            self._total_bytes = 0


# ---------------------------------------------------------
# Один generic store.
#
# Старое имя оставлено главным alias,
# потому что существующие tests/callers
# monkeypatch именно pdf_deep_handoff_store.
# ---------------------------------------------------------

pdf_deep_handoff_store = (
    DocumentDeepHandoffStore()
)


document_deep_handoff_store = (
    pdf_deep_handoff_store
)


# Backward compatibility.
PdfDeepHandoffStore = (
    DocumentDeepHandoffStore
)


def run_file_fast_job_with_handoff(
    *,
    bind,
    job_id: str,
    raw_file: bytes,
    filename: str,
    fast_runner=None,
) -> None:
    """
    Generic manual Fast wrapper:

        PDF
        DOCX
        XLSX

    Последовательность:

        offer(pending)
            ↓
        Fast
            ↓
        проверка сохранённого результата
            ↓
        activate(ready)

    Если Fast завершился ошибкой,
    источник удаляется.
    """

    store = (
        pdf_deep_handoff_store
    )

    owner = None

    fast_returned = False

    detected_type = None

    digest = (
        hashlib.sha256(
            raw_file
        )
        .hexdigest()
    )

    try:

        inspection = inspect_file(
            raw_file=raw_file,

            filename=filename,
        )

        detected_type = (
            inspection.detected_type
        )

        with Session(
            bind=bind
        ) as database:

            job = database.get(
                AnalysisJobRecord,
                job_id,
            )

            if (
                job is not None

                and job.analysis_type
                == "file"

                and job.mode
                == "fast"
            ):

                owner = (
                    job.owner_session_id
                )

                store.offer(
                    job_id=job_id,

                    owner_session_id=(
                        owner
                    ),

                    raw_file=(
                        raw_file
                    ),

                    file_sha256=(
                        digest
                    ),

                    detected_type=(
                        detected_type
                    ),
                )

    except Exception as error:

        logger.warning(
            "Document Deep handoff "
            "preparation failed: %s",
            type(
                error
            ).__name__,
        )

    try:

        runner = (
            fast_runner
            or run_file_fast_job
        )

        runner(
            bind=bind,

            job_id=job_id,

            raw_file=raw_file,

            filename=filename,
        )

        fast_returned = True

    finally:

        try:

            if (
                owner is None

                or detected_type
                is None

                or not fast_returned
            ):

                store.discard(
                    job_id
                )

                return

            with Session(
                bind=bind
            ) as database:

                job = database.get(
                    AnalysisJobRecord,
                    job_id,
                )

                source = (
                    database.get(
                        FileAnalysisRecord,
                        job.result_record_id,
                    )

                    if (
                        job is not None
                        and job.result_record_id
                    )

                    else None
                )

                valid = (
                    job is not None

                    and job.status
                    == "completed"

                    and job.mode
                    == "fast"

                    and job.owner_session_id
                    == owner

                    and source
                    is not None

                    and source.detected_type
                    == detected_type

                    and source.size_bytes
                    == len(
                        raw_file
                    )

                    and hmac.compare_digest(
                        source
                        .file_sha256
                        .lower(),

                        digest,
                    )
                )

                if valid:

                    store.activate(
                        job_id=job_id,

                        owner_session_id=(
                            owner
                        ),

                        file_sha256=(
                            digest
                        ),

                        detected_type=(
                            detected_type
                        ),
                    )

                else:

                    store.discard(
                        job_id
                    )

        except Exception as error:

            store.discard(
                job_id
            )

            logger.warning(
                "Document Deep handoff "
                "completion failed: %s",
                type(
                    error
                ).__name__,
            )


def run_pdf_fast_job_with_handoff(
    *,
    bind,
    job_id: str,
    raw_pdf: bytes,
    filename: str,
    fast_runner=None,
) -> None:
    """
    Backward-compatible PDF wrapper.
    """

    runner = (
        fast_runner
        or run_pdf_fast_job
    )

    def adapter(
        *,
        bind,
        job_id: str,
        raw_file: bytes,
        filename: str,
    ) -> None:

        runner(
            bind=bind,

            job_id=job_id,

            raw_pdf=raw_file,

            filename=filename,
        )

    run_file_fast_job_with_handoff(
        bind=bind,

        job_id=job_id,

        raw_file=raw_pdf,

        filename=filename,

        fast_runner=adapter,
    )