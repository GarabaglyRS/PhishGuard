OFFICE-C — Manual Deep parity

Скопируйте содержимое архива в корень проекта:
D:\phishing-analysis-system

Файлы заменяют существующие deep/file integration modules,
но сохраняют backward compatibility для PDF.

Что добавлено:
- generic in-memory handoff PDF/DOCX/XLSX;
- manual Deep source verification по ownership + SHA-256 + size;
- DOCX/XLSX text extraction для существующего Deep NLP;
- reuse mDeBERTa / fragment selector / DeepDocumentAnalysisRecord;
- generic /api/v1/deep/document/...;
- старые /api/v1/deep/pdf/... оставлены как aliases;
- My Checks показывает Deep для PDF/DOCX/XLSX;
- fallback re-upload принимает тот же тип документа.

После копирования:
python -m pytest tests/test_ooxml_manual_deep.py -v
python -m pytest tests/test_pdf_deep_job_preparation.py tests/test_pdf_deep_handoff.py tests/test_pdf_deep_job_service.py -v
python -m pytest

Живая проверка:
1. python -m uvicorn app.main:app
2. /file-analysis
3. загрузить DOCX или XLSX
4. открыть результат в "Мои проверки"
5. нажать Deep Analysis
6. проверить отдельный Deep job/result.
