# ROADMAP — Phishing Analysis System
**Актуально на 30.09.2026 — Office parity**

## Закрыто ранее
- [x] PDF manual/automatic Fast
- [x] PDF manual/automatic Deep
- [x] Messenger Routing
- [x] Email/Messenger automatic pipeline
- [x] Decision Policy
- [x] EML PDF Auto Deep
- [x] Security Events

## OFFICE-A — OOXML Fast core
- [x] Safe OOXML parser
- [x] DOCX text extraction
- [x] XLSX textual-cell extraction
- [x] external relationships / hyperlinks
- [x] embedded/OLE indicators
- [x] VBA indicator reuse
- [x] Excel external links
- [x] hidden sheets
- [x] Document MiniLM reuse
- [x] URL Analyzer reuse
- [x] File Risk Engine reuse
- [x] Deep recommendation
- [x] tests green

## OFFICE-B — Manual Fast
- [x] privacy-safe persistence в FileAnalysisRecord без миграции БД
- [x] единый Fast worker PDF/DOCX/XLSX
- [x] manual upload принимает PDF/DOCX/XLSX
- [x] generic API `/api/v1/files/analyze`
- [x] старый PDF API сохранён
- [x] history/my-checks использует тот же FileAnalysisRecord
- [ ] manual Deep для DOCX/XLSX

## OFFICE-C — Generic Deep
- [ ] generic Deep source verification PDF/DOCX/XLSX
- [ ] DOCX source text -> mDeBERTa Deep
- [ ] XLSX textual cells -> mDeBERTa Deep
- [ ] generic in-memory handoff
- [ ] same-file SHA-256 verification
- [ ] Deep history/report для всех типов
- [ ] manual UI Deep для DOCX/XLSX
- [ ] tests

## OFFICE-D — Automatic parity
- [ ] Messenger DOCX/XLSX Fast
- [ ] Messenger DOCX/XLSX Auto Deep
- [ ] Email DOCX/XLSX child jobs
- [ ] Email DOCX/XLSX Auto Deep
- [ ] Decision Policy reuse
- [ ] Security Events attachment UI
- [ ] live fixtures

## После Office parity
- [ ] UI / UX redesign
- [ ] `Email Fast Risk` -> `Email Analysis Risk`
- [ ] unified PDF/DOCX/XLSX report design
- [ ] regression/privacy/performance
- [ ] дипломная документация
