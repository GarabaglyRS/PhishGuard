OFFICE-C compatibility fix

Причина:
generic DOCX/XLSX Deep расширил PDF API, но два старых
PDF regression contracts не были сохранены полностью.

Исправлено:
1. PdfDeepHandoffStore.offer() снова принимает raw_pdf=...
2. activate() снова может вызываться без detected_type
3. api.pdf_deep_handoff_store снова доступен для monkeypatch
4. api.run_pdf_deep_job снова доступен и используется для PDF
5. MAX_DEEP_PDF_BYTES снова поддерживается
6. DOCX/XLSX generic Deep остаётся без изменений

Скопировать в корень проекта и заменить два файла.

Проверка:
python -m pytest tests/test_pdf_deep_handoff.py -v
python -m pytest tests/test_pdf_deep_api.py tests/test_pdf_deep_job_preparation.py tests/test_pdf_deep_job_service.py -v
python -m pytest tests/test_ooxml_manual_deep.py -v
python -m pytest
