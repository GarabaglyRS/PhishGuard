# ROADMAP — Phishing Analysis System
**Актуально на 30.09.2026 — full document parity scope**

## Закрыто
- [x] URL Analyzer
- [x] Text Analyzer
- [x] Email / EML Analyzer
- [x] File Inspector: PDF / DOCX / XLSX detection
- [x] PDF Fast
- [x] PDF Manual Deep
- [x] Messenger Routing / Automatic Text
- [x] Messenger PDF Fast / Auto Deep
- [x] Email PDF Fast child jobs / Auto Deep
- [x] Decision Policy: allowed / soc_review / action_required
- [x] Privacy-safe persistence
- [x] Security Events / automatic results UI

## Архитектурная граница
Decision Policy является достаточным выходом модуля анализа данных.

Не реализуем как обязательную часть дипломного модуля:
- полноценный SOC case-management;
- in_review / resolved workflow;
- quarantine / block / isolate;
- SOAR/EDR/DLP response actions.

Модуль анализа формирует риск и рекомендуемый дальнейший сценарий, а реагирование относится к внешним подсистемам.

# ТЕКУЩИЙ ЭТАП — OFFICE DOCUMENT PARITY

Цель: DOCX/XLSX должны получить тот же пользовательский жизненный цикл, что PDF, но с формат-специфичными статическими признаками.

## OFFICE-A — DOCX/XLSX Fast core
- [ ] Safe OOXML parser
- [ ] DOCX text extraction
- [ ] XLSX textual-cell extraction
- [ ] hyperlinks / external relationships
- [ ] embedded / OLE objects
- [ ] VBA indicator reuse from File Inspector
- [ ] Excel external links
- [ ] hidden sheet metadata
- [ ] existing Document MiniLM reuse
- [ ] existing URL Analyzer reuse
- [ ] shared File Risk Engine
- [ ] Deep recommendation
- [ ] privacy-safe persistence
- [ ] tests

## OFFICE-B — Manual parity
- [ ] manual upload accepts PDF/DOCX/XLSX
- [ ] Fast AnalysisJob for all three formats
- [ ] history/detail for DOCX/XLSX
- [ ] manual Deep available after Fast for DOCX/XLSX
- [ ] same-file SHA-256 verification
- [ ] generic in-memory Deep handoff
- [ ] UI Fast -> optional Deep

## OFFICE-C — Generic Deep
- [ ] generic document source extraction
- [ ] PDF source extraction retained
- [ ] DOCX Deep fragments
- [ ] XLSX Deep fragments from textual cells
- [ ] reuse existing fragment selector
- [ ] reuse mDeBERTa Deep NLP
- [ ] generic DeepDocumentAnalysisRecord
- [ ] no raw document text persistence
- [ ] tests

## OFFICE-D — Automatic parity
- [ ] Messenger DOCX/XLSX Fast
- [ ] Messenger DOCX/XLSX Auto Deep
- [ ] Email DOCX/XLSX Fast child jobs
- [ ] Email DOCX/XLSX Auto Deep
- [ ] Automatic Deep Policy reuse
- [ ] Decision Policy reuse
- [ ] attachment hierarchy in Security Events
- [ ] tests + live fixtures

## После Office parity — UI / UX
- [ ] `Email Fast Risk` -> `Email Analysis Risk` в пользовательском UI
- [ ] unified PDF/DOCX/XLSX terminology
- [ ] manual/automatic visual consistency
- [ ] attachment cards
- [ ] Fast/Deep/Decision hierarchy
- [ ] navigation / spacing / responsive states
- [ ] error/loading/empty states

## Финал
- [ ] regression suite
- [ ] demo fixtures
- [ ] performance measurements
- [ ] privacy regression
- [ ] актуализация НИР/диплома
- [ ] финальные screenshots
