# План разработки Phishing Analysis System

## 0. Зафиксированные правила проекта
- [x] Текущие подробные отчёты URL / Text / EML / File считаются стабильными и не упрощаются без отдельного согласования.
- [x] «Мои проверки» и карточки последних проверок дополняют аналитические отчёты, а не заменяют их.
- [x] Исходные чувствительные данные не сохраняются в истории: полный URL, тело EML, исходный PDF и извлечённый текст.
- [x] Время в БД хранится в UTC.
- [ ] В пользовательском UI отображать время в Europe/Moscow.

## 1. Базовая инфраструктура — выполнено
- [x] FastAPI-приложение и локальный web UI.
- [x] Endpoint `/health`.
- [x] SQLAlchemy + SQLite для прототипа.
- [x] Автоматические тесты.
- [x] Автоматическая проверка Jinja-шаблонов.

## 2. URL Analyzer — выполнено
### 2.1 Нормализация, эвристики, Unicode и whitelist
- [x] Строгая нормализация URL и защита от некорректного ввода.
- [x] URL без схемы принимается только при наличии домена/IP; одиночные слова не превращаются в URL.
- [x] Unicode/Punycode, определение алфавитов, mixed scripts и homoglyph detection.
- [x] Тайпсквоттинг, brand impersonation, brand in subdomain, letter→digit substitutions.
- [x] Public + corporate whitelist.
- [x] Мягкая trust-корректировка, whitelist не отменяет остальные проверки.
- [x] High-признаки ограничивают снижение риска.
- [x] Объяснимые evidence и trust signals.
- [x] Тесты нормализации, Unicode и whitelist.

### 2.2 ML URL
- [x] Аудит и очистка `dataset.csv`.
- [x] Нормализованный dataset без повреждённых строк, неизвестных меток, конфликтов и дублей.
- [x] Train/validation/test без пересечения registered domains.
- [x] Logistic Regression и Random Forest обучены и сравнены.
- [x] Для внедрения выбрана Logistic Regression без HTTPS-признака.
- [x] Сохранены модель, threshold, признаки и метаданные.
- [x] ML подключён к API/web и URL Risk Engine.

### 2.3 Threat Intelligence / Google Safe Browsing
- [x] Local TI реализован как внутренний источник IoC.
- [x] Local TI подключён к URL Risk Engine.
- [x] Google Safe Browsing v5 подключён.
- [x] Реализован protobuf parser Safe Browsing v5.
- [x] Подтверждено обнаружение официального phishing test URL.
- [x] Повторно подтверждено: `status=available`, `matched=true`, `risk_score=100`.
- [x] URL history хранит статусы `local_indicators` и `google_safe_browsing_v5`.

### 2.4 История URL
- [x] Таблица `url_analyses`, UUID, timestamps.
- [x] Сохраняются heuristic/ML/TI/trust/final scores и evidence.
- [x] Полный URL не сохраняется; сохраняются safe origin и SHA-256.
- [x] Административная история, detail по UUID, filters и pagination.
- [x] Интеграционные тесты истории.

## 3. Text Analyzer — выполнено
- [x] Нормализация текста.
- [x] Heuristics: urgency, threat, authority, secrecy, credentials, financial, reward, action.
- [x] URL extraction и передача URL в URL Analyzer.
- [x] Text Risk Engine, API, web UI и history.
- [x] Multilingual zero-shot NLP.
- [x] Phishing-class probability определяет NLP risk.
- [x] NLP categories используются как объяснения и не должны самостоятельно повышать итоговый риск.
- [x] Текущий подробный Text UI закреплён.
- [ ] Физически закрепить `TEXT_NLP_MODEL=mDeBERTa` независимо от document NLP.
- [ ] После разделения моделей сохранять/показывать фактически использованную модель и версию.

## 4. Email / EML Analyzer — выполнено
### 4.1 Safe parser
- [x] Безопасный EML parser с ограничением размера.
- [x] Subject / From / To / CC / Date / Reply-To / Return-Path / Message-ID.
- [x] plain/html text и href extraction.
- [x] Чтение `Authentication-Results`, SPF/DKIM/DMARC из заголовков EML.
- [x] Attachment metadata + SHA-256; вложения не запускаются.

### 4.2 Analytical core
- [x] Header rules и registered-domain comparison.
- [x] SPF/DKIM/DMARC fail handling; отсутствие результатов не считается автоматическим phishing.
- [x] Body → Text Analyzer.
- [x] URLs/hrefs → URL Analyzer.
- [x] Static attachment metadata analysis.
- [x] Email Risk Engine.
- [x] Реальный Replit newsletter используется как regression case.

### 4.3 EML history
- [x] Таблица `email_analyses`, UUID, privacy-safe persistence.
- [x] Исходный EML/body/полные email addresses не сохраняются.
- [x] Subject хранится как SHA-256 + length.
- [x] Registered sender domains сохраняются.
- [x] SPF/DKIM/DMARC сохраняются и снова корректно отображаются.
- [x] Сохраняются component scores, Text/NLP details, URL details и attachment details.
- [x] Privacy-safe URL без path/query/fragment.
- [x] Пользовательский EML detail снова показывает auth, domains, Text/NLP, URL ML/TI и PDF attachment details.
- [x] Admin history + filters + pagination + API.

## 5. File Analyzer — инфраструктура выполнена
- [x] File Inspector: PDF/DOCX/XLSX identification, SHA-256, safe filename.
- [x] Extension/content mismatch detection.
- [x] Safe ZIP inspection, entry/uncompressed/compression-ratio limits, path traversal protection.
- [x] VBA component detection.
- [x] Файлы не извлекаются на диск.
- [x] Автоматические tests File Inspector.

## 6. PDF Analyzer — выполнено
### 6.1 Core
- [x] `pypdf`.
- [x] Page/content-stream/text limits.
- [x] Safe text extraction.
- [x] JavaScript / OpenAction / Additional Actions / Launch / embedded files.
- [x] HTTP/HTTPS URL extraction from annotations.
- [x] URL → URL Analyzer.
- [x] File/PDF Risk Engine.
- [x] PDF active content не выполняется.

### 6.2 Web/API/history
- [x] Safe upload, API, Swagger, web page.
- [x] Final/structural/text/URL scores, SHA-256, page count, active-content signals, NLP и URLs отображаются.
- [x] Таблица `file_analyses` и privacy-safe history.
- [x] Admin file history, filters, pagination, API.
- [x] Privacy regression tests.

### 6.3 Performance diagnosis
- [x] Ограничен объём document text for NLP.
- [x] Для длинного PDF используется выборка текста.
- [x] Text и URL analysis разделены.
- [x] URL deduplication и лимит количества URL.
- [x] `analysis_limited` при применении лимитов.
- [x] Timing logs.
- [x] На реальном PDF: parser ≈0.55s, bottleneck — mDeBERTa NLP ≈489s.
- [x] MiniLM вручную показала существенно более быстрый результат.

## 7. EML → PDF integration
- [x] PDF attachment анализируется во время EML analysis.
- [x] Binary PDF content не сохраняется.
- [x] PDF risk участвует в attachment risk без двойного учёта.
- [x] В EML UI/history видны PDF structural/text/URL scores и основные structural signals.
- [x] Privacy-safe PDF summary хранится в EML history.
- [x] PDF extracted text и full URLs не сохраняются.
- [ ] Добавить/подтвердить regression test `EML → PDF`.
- [ ] Добавить/подтвердить privacy regression test PDF attachment.

## 8. USER-1 — пользовательские проверки — выполнено
- [x] Anonymous UUID browser session + HttpOnly cookie.
- [x] Таблица `analysis_jobs`.
- [x] Jobs привязаны к browser session.
- [x] «Мои проверки».
- [x] `queued / running / completed / failed`, progress, current stage и status API.
- [x] Polling status.
- [x] Ownership tests.
- [x] URL / Text / EML / File подключены к jobs.
- [x] Последняя проверка каждого типа сохраняется при переходе между вкладками.
- [x] Completed results повторно открываются.
- [x] User history и global admin history разделены.
- [x] Текущие подробные URL/Text/EML/PDF reports восстановлены и закреплены.

### Production background processing
- [x] Текущий промежуточный in-process background механизм FastAPI работает.
- [ ] Перейти на durable external queue/worker для production.
- [ ] Jobs должны переживать рестарт web process.
- [ ] Добавить retry/error policy worker.

# 9. NLP-2 — ТЕКУЩИЙ ЭТАП: каскадный анализ документов

## 9.1 Зафиксированная архитектура
- [x] URL → URL Analyzer, без NLP.
- [x] Text tab → mDeBERTa.
- [x] Ordinary EML body → mDeBERTa.
- [x] PDF/DOCX/XLSX Fast → multilingual MiniLM.
- [x] EML document attachments Fast → multilingual MiniLM.
- [x] MiniLM — один сигнал, а не доказательство безопасности.
- [x] Low MiniLM не отменяет structural / URL / heuristic risk.
- [x] Deep доступен независимо от Fast result.
- [x] Deep → mDeBERTa background по выбранным фрагментам, не по всему большому документу.

## 9.2 NLP-2A — физическое разделение моделей — СЛЕДУЮЩЕЕ
- [ ] `TEXT_NLP_MODEL=MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`.
- [ ] `DOCUMENT_NLP_MODEL=MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli`.
- [ ] Создать отдельный Document NLP service и отдельный model cache.
- [ ] Не менять Text Analyzer при подключении Document NLP.
- [ ] Перевести PDF Fast на Document NLP / MiniLM.
- [ ] Перевести PDF attachments EML на тот же Document NLP / MiniLM.
- [ ] Сохранять `nlp_mode=fast`.
- [ ] Сохранять model name/version документа.
- [ ] Показывать mode/model, не упрощая текущий report.
- [ ] Повторно измерить PDF и EML+PDF time.
- [ ] Добавить regression tests model separation.

## 9.3 NLP-2B — Fast → Deep escalation
- [ ] Экспериментально определить uncertainty zone.
- [ ] Recommend Deep при medium/high Fast result.
- [ ] Recommend Deep при NLP uncertainty.
- [ ] Recommend Deep при NLP/heuristic conflict.
- [ ] Recommend Deep при suspicious URL/structure.
- [ ] Recommend Deep при `analysis_limited=true`.
- [ ] Recommend Deep, если high в основном вызван NLP.
- [ ] Structural/URL/TI high risk не снижается из-за NLP.
- [ ] Manual Deep доступен даже при low.
- [ ] Не писать «безопасен» только из-за low MiniLM.

## 9.4 NLP-2C — Deep Analysis
- [ ] Deep document analysis на mDeBERTa.
- [ ] Intelligent fragment selection.
- [ ] Не анализировать весь большой документ вслепую.
- [ ] Background job + `parent_job_id` Fast→Deep.
- [ ] Fast result виден сразу, Deep result отдельно.
- [ ] Button Deep Analysis.
- [ ] `queued/running/completed/failed` для Deep.
- [ ] Duration warning.
- [ ] Recompute document risk без отмены structural/URL signals.
- [ ] Сохранять Deep model/version.
- [ ] Измерить реальное время Deep и оптимизировать до практического уровня.

## 9.5 NLP-2D — validation
- [ ] Один labeled set phishing/legitimate documents для MiniLM и mDeBERTa.
- [ ] Измерить inference time.
- [ ] TP / TN / FP / FN.
- [ ] precision / recall / F1.
- [ ] Отдельно MiniLM false negatives.
- [ ] Empirical Fast→Deep thresholds.
- [ ] Результаты для НИР.

## 10. DOCX Analyzer — после стабилизации NLP-2
- [ ] Safe DOCX/DOCM parsing без запуска макросов.
- [ ] Text extraction.
- [ ] URL + relationships extraction.
- [ ] Embedded objects / VBA analysis.
- [ ] URLs → URL Analyzer.
- [ ] MiniLM Fast document NLP.
- [ ] Deep mDeBERTa.
- [ ] Risk Engine integration.
- [ ] Web/API/history.
- [ ] Tests + privacy regression tests.
- [ ] EML DOCX attachment integration.

## 11. XLSX Analyzer — после DOCX
- [ ] Safe XLSX/XLSM parsing.
- [ ] Text/formula extraction для анализа.
- [ ] URL + relationships extraction.
- [ ] VBA/macros + embedded objects analysis.
- [ ] URLs → URL Analyzer.
- [ ] MiniLM Fast document NLP.
- [ ] Deep mDeBERTa.
- [ ] Risk Engine integration.
- [ ] Web/API/history.
- [ ] Tests + privacy regression tests.
- [ ] EML XLSX attachment integration.

## 12. UI / UX backlog
- [ ] Переместить карточку «Последняя проверка» File Analyzer из верхней части страницы.
- [ ] Унифицировать расположение карточки последней проверки URL/Text/Email/File.
- [ ] Сделать карточку компактной/сворачиваемой.
- [ ] Сгруппировать повторяющиеся privacy-safe URL в EML history.
- [ ] Унифицировать pagination URL/Text/Email/File.
- [ ] Не показывать pagination при одной странице.
- [ ] UI time → Europe/Moscow.
- [x] DB time → UTC.
- [x] User/admin navigation визуально разделена.
- [ ] Финально унифицировать верхнюю навигацию после функциональных модулей.
- [ ] Финальный adaptive redesign после завершения анализаторов.

## 13. ADMIN / Authentication
- [x] Базовый `/admin` и global histories отделены от «Моих проверок».
- [ ] Authentication.
- [ ] `user_id`.
- [ ] Admin role.
- [ ] Restrict `/admin` and `/history*` to admin.
- [ ] Hide global journal from ordinary user.
- [ ] После auth заменить anonymous browser linkage на `user_id`.

## 14. PostgreSQL / Alembic / Deployment
- [ ] Перенести рабочую БД на PostgreSQL.
- [ ] Настроить Alembic и миграции существующих таблиц.
- [ ] Production deployment на always-on VPS/VM/server.
- [ ] Linux + Docker Compose.
- [ ] Durable queue/worker, например Redis + worker.
- [ ] Reverse proxy + HTTPS.
- [ ] Проверить восстановление jobs после рестарта компонентов.

## 15. Mattermost
- [ ] Mattermost adapter.
- [ ] URL Analyzer integration.
- [ ] Text Analyzer integration.
- [ ] File/attachment integration.
- [ ] Integration tests.

## 16. Общая валидация анализаторов
- [ ] Control sets legitimate/phishing URL, Text, EML, Files.
- [ ] FP/FN каждого модуля.
- [ ] precision/recall/F1 где применимо.
- [ ] Проверить low/medium/high thresholds.
- [ ] Откалибровать Risk Engines по экспериментам.
- [ ] Добавить regression cases FP/FN.
- [ ] Отдельно держать Replit newsletter как known false-positive case.
- [ ] Сравнить используемые методы.
- [ ] Зафиксировать результаты для НИР.

## 17. НИР / диплом
- [ ] Threat model и architecture.
- [ ] URL heuristics + LR + TI + GSB.
- [ ] Text heuristics + mDeBERTa.
- [ ] EML safe parsing + reported SPF/DKIM/DMARC + domain consistency.
- [ ] File/PDF static analysis.
- [ ] Privacy-safe history.
- [ ] Performance experiment mDeBERTa ≈489s vs MiniLM Fast.
- [ ] Cascade Fast MiniLM → Deep mDeBERTa.
- [ ] FP/FN/precision/recall/F1 results.
- [ ] Limitations/future work.
- [ ] Итоговое оформление НИР/диплома.

# Ближайшая последовательность работ
1. NLP-2A: физически разделить Text NLP и Document NLP.
2. PDF Fast → MiniLM без изменения structural/heuristic/URL анализа.
3. EML PDF attachments → тот же MiniLM Fast.
4. Timing + regression tests.
5. Fast→Deep recommendation rules.
6. Deep mDeBERTa background по выбранным фрагментам.
7. DOCX Analyzer.
8. XLSX Analyzer.
9. PostgreSQL/Alembic/auth/admin/Mattermost.
10. Final validation, UI polish и НИР.


-------------------------------------
#####################################
-------------------------------------

# ROADMAP — Phishing Analysis System


## Базовое аналитическое ядро

- [x] Реализован URL Analyzer.
- [x] Реализованы URL heuristics.
- [x] Реализован ML-анализ URL на Logistic Regression.
- [x] Реализована локальная Threat Intelligence.
- [x] Подключён Google Safe Browsing.
- [x] Реализован URL Risk Engine.
- [x] Реализована privacy-safe история URL.

- [x] Реализован Text Analyzer.
- [x] Реализованы эвристики социальной инженерии.
- [x] Подключена multilingual mDeBERTa.
- [x] Реализован анализ URL внутри текста.
- [x] Реализован Text Risk Engine.
- [x] Реализована privacy-safe история Text.

- [x] Реализован безопасный EML Parser.
- [x] Реализован Email Header Analyzer.
- [x] Реализован анализ SPF / DKIM / DMARC из заголовков.
- [x] Text Analyzer интегрирован в Email Analyzer.
- [x] URL Analyzer интегрирован в Email Analyzer.
- [x] Реализован анализ вложений EML.
- [x] Реализован Email Risk Engine.
- [x] Реализована privacy-safe история EML.

- [x] Реализован File Inspector.
- [x] Реализован PDF Analyzer.
- [x] Реализован structural-анализ PDF.
- [x] Реализован Fast NLP для PDF на multilingual MiniLM.
- [x] Реализован анализ URL внутри PDF.
- [x] Реализован File/PDF Risk Engine.
- [x] PDF Analyzer интегрирован с EML-вложениями.
- [x] Реализована privacy-safe история PDF.


## Пользовательские задания

- [x] Создана анонимная UUID-сессия пользователя.
- [x] Создана таблица analysis_jobs.
- [x] URL подключён к пользовательским заданиям.
- [x] Text подключён к пользовательским заданиям.
- [x] EML подключён к пользовательским заданиям.
- [x] File подключён к пользовательским заданиям.
- [x] Реализован раздел «Мои проверки».
- [x] Реализованы queued / running / completed / failed.
- [x] Реализован polling длительных заданий.
- [x] Реализованы ownership-тесты.


## Fast / Deep PDF

- [x] Fast PDF использует MiniLM + structure + URL.
- [x] Deep использует mDeBERTa.
- [x] Реализован Deep Fragment Selector.
- [x] Учитываются начало / середина / конец документа.
- [x] Учитывается URL-контекст.
- [x] Учитывается suspicious-text контекст.
- [x] Количество Deep-фрагментов ограничено.
- [x] Реализован Deep Recommendation Service.
- [x] Реализованы optional / recommended / strongly_recommended.
- [x] Реализована отдельная Deep aggregation logic.
- [x] Разделены strongest fragment и document-level score.
- [x] Реализованы not_phishing / uncertain / phishing.
- [x] Deep сохраняется отдельно от Fast.
- [x] Fast score не перезаписывается Deep.
- [x] Реализован Deep background job.
- [x] Реализован Deep API.
- [x] Реализован Deep UI для standalone PDF.
- [x] Deep job связывается с Fast через parent_job_id.
- [x] Проверяется SHA-256 повторно загруженного PDF.
- [x] Исходный PDF не сохраняется.
- [x] Реальный Deep проверен на длинном PDF.
- [x] Получено реальное время Deep.
- [x] Исправлен UX завершённого Deep-отчёта.


## ARCH-0 — согласование архитектуры с НИР-3

- [x] Зафиксированы два режима: ручной и автоматический.
- [x] Ручные URL / Text / EML / File проверки сохраняются.
- [x] Автоматический режим переиспользует существующее аналитическое ядро.
- [x] Основные автоматические каналы диплома: Email и Corporate Messenger.
- [x] Зафиксирована граница Collection Module / Analysis Module.
- [x] Collection Module выполняет transport/source normalization.
- [x] Analysis Module выполняет security preprocessing и анализ.
- [x] Для дипломного стенда Collection Module реализуется как collector_stub.
- [x] Collector Stub использует synthetic / anonymized fixtures.
- [x] Зафиксированы роли employee и security.
- [x] Отдельная бизнес-роль administrator не используется.
- [x] SQLite остаётся БД экспериментального прототипа.
- [x] BackgroundTasks остаются механизмом прототипа.
- [x] PostgreSQL / Celery / Redis / Docker не выдаются за реализованные технологии.


## ARCH-1 — Normalized Event Contract

- [x] Создан пакет app/intake.
- [x] Создан NormalizedEvent.
- [x] Создан Email Event.
- [x] Создан Corporate Messenger Event.
- [x] Зафиксирован schema_version.
- [x] Зафиксированы event_id / channel / source_system / occurred_at.
- [x] Созданы sender / recipients.
- [x] Создан ArtifactReference.
- [x] Email требует EML artifact.
- [x] Messenger принимает text и/или artifact.
- [x] occurred_at требует timezone.
- [x] Collection Module запрещено передавать phishing/risk verdict.
- [x] First contact является контекстом, а не verdict.
- [x] Добавлены и пройдены тесты NormalizedEvent.


## ARCH-2 — Intake API

- [x] Создан POST /api/v1/intake/events.
- [x] Валидируется Email NormalizedEvent.
- [x] Валидируется Messenger NormalizedEvent.
- [x] Raw payload не возвращается в Intake response.
- [x] Неизвестные каналы отклоняются.
- [x] Risk/verdict поля от Collection Module отклоняются.
- [x] Добавлены тесты Intake API.
- [x] Intake Router подключён к app/main.py.
- [x] Intake отображается отдельным разделом Swagger.
- [x] Выполнен полный pytest.


## ARCH-3 — Security Event Persistence

- [x] Создан SecurityEventRecord.
- [x] Создана отдельная таблица security_events.
- [x] SecurityEvent отделён от пользовательской истории ручных проверок.
- [x] Сохраняются event_id / channel / source_system / occurred_at.
- [x] Сохраняется privacy-safe Messenger context.
- [x] Добавлен routing_status.
- [x] Добавлен routing_risk_score.
- [x] Добавлены routing_reasons.
- [x] Добавлен primary_analysis_job_id.
- [x] Добавлены Fast-result поля.
- [x] Добавлены Auto Deep поля.
- [x] Добавлены Decision Policy поля.
- [x] Raw Messenger text не сохраняется.
- [x] EML не сохраняется в SecurityEventRecord.
- [x] Полные sender / recipient addresses не сохраняются.
- [x] Реализована идемпотентность event_id.
- [x] Повторный event_id не создаёт второе событие.
- [x] Проверена реальная запись событий в SQLite.
- [x] Выполнены persistence regression tests.


## ARCH-4 — Collector Stub

- [x] Создан отдельный collector_stub.
- [x] Collector Stub не является частью Analysis Module.
- [x] Реализовано EML → NormalizedEmailEvent.
- [x] Реализовано Messenger JSON → NormalizedMessengerEvent.
- [x] Collector не вычисляет phishing risk.
- [x] Collector не вычисляет routing_risk_score.
- [x] Используются стабильные event_id.
- [x] Добавлен legitimate Email fixture.
- [x] Добавлен suspicious Email fixture.
- [x] Добавлен Messenger normal colleague fixture.
- [x] Добавлен Messenger first contact fixture.
- [x] Добавлен Messenger compromised colleague fixture.
- [x] Добавлены тесты Collector Stub.
- [x] Проверен dry-run.
- [x] Проверен Collector → Intake API.
- [x] Проверена повторная доставка event_id.
- [x] Проверено появление пяти событий в security_events.
- [x] ARCH-4 завершён.


## EMAIL-AUTO — автоматический Email pipeline

- [x] Реализован EML artifact resolver.
- [x] Проверяется SHA-256 EML.
- [x] Проверяется размер EML.
- [x] Реализована защита от path traversal.
- [x] Email Event автоматически создаёт AnalysisJob.
- [x] Automatic job использует mode=automatic.
- [x] SecurityEvent связывается с AnalysisJob.
- [x] Используется существующий analyze_email().
- [x] Используется существующий save_email_analysis().
- [x] Ручной Email Analyzer не дублируется.
- [x] Создаётся EmailAnalysisRecord.
- [x] Fast score переносится в SecurityEvent.
- [x] Fast risk level переносится в SecurityEvent.
- [x] Email routing_status = not_applicable.
- [x] Повторный Email event_id не создаёт второй job.
- [x] Legitimate synthetic Email получил 3 / low.
- [x] Suspicious synthetic Email получил 80 / high.
- [x] Оба automatic Email jobs завершились completed.
- [x] Полный pytest проходит.
- [x] EMAIL-AUTO завершён.


## EMAIL-AUTO-ATTACHMENT — обязательный сценарий EML + PDF

- [ ] Создать synthetic EML с PDF-вложением.
- [ ] Передать EML через Collector Stub.
- [ ] Подтвердить извлечение PDF из EML.
- [ ] Подтвердить запуск существующего PDF Fast Analyzer.
- [ ] Проверить structural / MiniLM / URL анализ PDF.
- [ ] Проверить влияние PDF-вложения на итоговый Email risk.
- [ ] Проверить privacy-safe attachment_results.
- [ ] Не сохранять исходный PDF и извлечённый текст.
- [ ] Выполнить этот сценарий до DEEP-AUTO / EML-DEEP.


## MSG-ROUTING — предварительная маршрутизация Messenger

- [x] Создан Messenger Routing Service.
- [x] Введён routing_risk_score.
- [x] routing_risk_score отделён от phishing risk.
- [x] Зафиксирован первоначальный routing threshold.
- [x] Учитывается first contact.
- [x] Учитывается external sender.
- [x] Учитывается interaction gap.
- [x] Учитывается URL.
- [x] Учитывается attachment.
- [x] Учитываются credentials hints.
- [x] Учитываются urgency / threat hints.
- [x] Учитывается financial context.
- [x] Known contact не снижает risk автоматически.
- [x] Сохраняются privacy-safe routing_reasons.
- [x] Matched raw text не сохраняется.
- [x] Routing подключён к Intake API.
- [x] Повторный event_id не пересчитывает результат.
- [x] Normal colleague → filtered / 0.
- [x] First contact → analysis_required / 30.
- [x] Compromised known colleague → analysis_required / 75.
- [x] Подтверждены причины URL + credentials + urgency.
- [x] Выполнен полный pytest.
- [x] MSG-ROUTING завершён.


## MSG-AUTO — автоматический Messenger Analysis

- [ ] Запускать тяжёлый анализ только для analysis_required.
- [ ] filtered не считать доказательством безопасности.
- [ ] Передавать текст в существующий Text Analyzer.
- [ ] Использовать mDeBERTa только после Routing.
- [ ] Передавать URL в существующий URL Analyzer.
- [ ] Передавать attachments в File Analyzer.
- [ ] Создавать automatic AnalysisJob.
- [ ] Связывать SecurityEvent → AnalysisJob → результат.
- [ ] Получать fast_risk_score.
- [ ] Не складывать routing_risk_score и fast_risk_score арифметически.
- [ ] Проверить first contact.
- [ ] Проверить compromised colleague.
- [ ] Проверить external sender.
- [ ] Создать synthetic scenario: known colleague + attachment.
- [ ] Проверить, что known colleague + attachment → analysis_required.
- [ ] Проверить передачу attachment в File Analyzer.
- [ ] Добавить regression tests.


## SOC-UI-A — автоматические события

- [ ] Создать страницу /security/events.
- [ ] Использовать реальные данные security_events.
- [ ] Не создавать отдельные демонстрационные mock-данные.
- [ ] Показывать channel.
- [ ] Показывать source_system.
- [ ] Показывать processing_status.
- [ ] Показывать Email fast_risk_score.
- [ ] Показывать Email fast_risk_level.
- [ ] Показывать Messenger routing_risk_score.
- [ ] Показывать Messenger routing_status.
- [ ] Показывать privacy-safe routing_reasons.
- [ ] Показывать время события.
- [ ] Показывать event_id в технической части.
- [ ] Не показывать raw Messenger text.
- [ ] Не показывать raw EML.
- [ ] Не смешивать Security Events с «Моими проверками».
- [ ] Добавить пустое состояние.
- [ ] Добавить понятные badge статусов.
- [ ] Пока не вводить обязательную AUTH-защиту страницы.
- [ ] Позже закрыть /security/* ролью security.
- [ ] Добавить regression tests страницы.
- [ ] Выполнить полный pytest.
- [ ] Сделать контрольный скриншот SOC Events.


## MSG-AUTO — автоматический Messenger Analysis

- [ ] Запускать тяжёлый анализ только для analysis_required.
- [ ] filtered не считать доказательством безопасности.
- [ ] Передавать текст в существующий Text Analyzer.
- [ ] Использовать mDeBERTa только после Routing.
- [ ] Передавать URL в существующий URL Analyzer.
- [ ] Передавать attachments в File Analyzer.
- [ ] Создавать automatic AnalysisJob.
- [ ] Связывать SecurityEvent → AnalysisJob → результат.
- [ ] Получать fast_risk_score.
- [ ] Не складывать routing_risk_score и fast_risk_score арифметически.
- [ ] Проверить first contact.
- [ ] Проверить compromised colleague.
- [ ] Проверить external sender.
- [ ] Проверить сообщение с attachment.
- [ ] Добавить regression tests.

## MSG-AUTO — автоматический Messenger Analysis

- [x] MSG-AUTO-A1: создан automatic Messenger Text job.
- [x] analysis_required разрешает создание automatic AnalysisJob.
- [x] filtered не позволяет создать automatic Text job.
- [x] Используется существующий analyze_text().
- [x] Используется существующий save_text_analysis().
- [x] Сохраняется TextAnalysisRecord.
- [x] fast_risk_score отделён от routing_risk_score.
- [x] fast_risk_level сохраняется отдельно.
- [x] Routing result не изменяется после Fast Analysis.
- [x] Raw Messenger text не сохраняется в SecurityEvent.
- [x] Добавлен worker failure regression test.
- [x] MSG-AUTO-A1 tests подтверждены пользователем.

- [x] MSG-AUTO-A2: automatic Messenger Text job подключён к Intake.
- [x] filtered не запускает тяжёлый Text Analysis.
- [x] Повторный Messenger event_id не создаёт второй AnalysisJob.
- [x] Real first contact проверен через Collector Stub.
- [x] First contact: Routing 30 → Fast 47 / MEDIUM.
- [x] Real compromised colleague проверен через Collector Stub.
- [x] Compromised colleague: Routing 75 → Fast 48 / MEDIUM.
- [x] Normal colleague остаётся filtered без Text AnalysisJob.
- [x] Messenger Fast result отображается в SOC UI.
- [x] Сделаны демонстрационные screenshots Routing → Fast.
- [x] MSG-AUTO-A завершён.

## MSG-AUTO-B — Messenger attachments

- [x] Создан synthetic known colleague + PDF attachment.
- [x] Текст сообщения нейтральный.
- [x] Attachment является единственным Routing signal.
- [x] Known contact не исключает проверку вложения.
- [x] Routing = 30 / analysis_required.
- [x] Collector передаёт PDF через ArtifactReference.
- [x] Проверяются SHA-256 и размер.
- [x] Создаётся automatic File AnalysisJob.
- [x] PDF job связан с primary Text job.
- [x] Используется существующий PDF Fast Analyzer.
- [x] Text Fast и PDF Fast не складываются.
- [x] Реальный PDF Fast = 0 / LOW.
- [x] Raw PDF не сохраняется в SecurityEvent.
- [x] Результат отображается в SOC UI.
- [x] Regression tests зелёные.
- [x] Сделан демонстрационный screenshot.
- [x] MSG-AUTO-B завершён.

## MSG-AUTO-B — Messenger attachments

- [x] MSG-AUTO-B1: Collector передаёт Messenger attachment.
- [x] Создан synthetic known colleague + PDF.
- [x] Текст fixture нейтральный.
- [x] ArtifactReference содержит pdf / ref / SHA-256 / size.
- [x] Path traversal запрещён на стороне Collector.
- [x] NormalizedEvent принимает Messenger PDF.
- [x] Attachment является единственным Routing signal.
- [x] MSG-AUTO-B1 tests подтверждены пользователем.

- [ ] MSG-AUTO-B2A: создать Analysis-side PDF artifact resolver.
- [ ] Проверять scheme / path.
- [ ] Проверять SHA-256.
- [ ] Проверять размер.
- [ ] Создавать automatic File job.
- [ ] Связывать PDF job с primary Text job через parent_job_id.
- [ ] Использовать существующий run_pdf_fast_job().
- [ ] Не сохранять raw PDF.

- [ ] MSG-AUTO-B2B: подключить File job к Intake.
- [ ] Проверить реальный Collector → Intake → Routing → PDF Fast.
- [ ] Показать Text Fast и PDF Fast раздельно в SOC UI.
- [ ] Сделать screenshot Messenger + PDF.
- [ ] Завершить MSG-AUTO-B.

## MSG-AUTO-B — Messenger attachments

- [x] Synthetic known colleague + PDF.
- [x] Attachment является единственным Routing signal.
- [x] Routing 30 / analysis_required.
- [x] Text Fast = 12 / LOW.
- [x] PDF Fast = 0 / LOW.
- [x] Known contact не исключает проверку вложения.
- [x] Отдельный automatic File job.
- [x] PDF job связан с Text job.
- [x] SOC UI показывает Text и PDF отдельно.
- [x] Regression tests зелёные.
- [x] Screenshot сохранён.
- [x] MSG-AUTO-B завершён.

## EMAIL-AUTO-ATTACHMENT

- [x] Подтверждено: automatic Email использует существующий analyze_email().
- [x] Подтверждено: analyze_email извлекает PDF payload.
- [x] Подтверждено: PDF передаётся в существующий attachment/PDF Analyzer.
- [x] Подтверждено: PDF score участвует в attachment_score.
- [ ] Проверить точный MIME/parser contract.
- [ ] Проверить privacy-safe persistence PDF attachment result.
- [ ] Создать meeting_document.pdf.
- [ ] Создать legitimate_with_pdf_001.eml.
- [ ] Добавить fixture в Collector Stub.
- [ ] Regression test: EML → PDF extraction.
- [ ] Regression test: PDF Fast действительно вызван.
- [ ] Regression test: attachment result сохранён.
- [ ] Реальный Collector → Intake → Email Analyzer → PDF Fast.
- [ ] Показать PDF attachment result в SOC UI.
- [ ] Сделать screenshot Email + PDF.
- [ ] Завершить EMAIL-AUTO-ATTACHMENT до DEEP-AUTO.

## EMAIL-AUTO-ATTACHMENT

- [x] Automatic Email использует существующий analyze_email().
- [x] EML Parser извлекает вложения в память.
- [x] PDF определяется по содержимому, а не только по имени/MIME.
- [x] Каждый PDF отдельно передаётся существующему PDF Analyzer.
- [x] PDF results участвуют в attachment_score.
- [x] История сохраняет privacy-safe attachment_results.

- [ ] Создать synthetic EML с несколькими вложениями.
- [ ] Добавить meeting_agenda.pdf — безопасный PDF.
- [ ] Добавить security_notice.pdf — отдельный подозрительный PDF.
- [ ] Добавить notes.txt — обычное не-PDF вложение.
- [ ] Проверить attachment_count = 3.
- [ ] Проверить pdf_attachment_count = 2.
- [ ] Проверить PDF #1 отдельным Fast Analyzer.
- [ ] Проверить PDF #2 отдельным Fast Analyzer.
- [ ] Проверить, что TXT не передаётся PDF Analyzer.
- [ ] Проверить attachment_score по наиболее сильному сигналу.
- [ ] Проверить влияние attachment_score на общий Email risk.
- [ ] Проверить три privacy-safe attachment_results.
- [ ] Проверить Collector → Intake → Email → attachments end-to-end.
- [ ] Отобразить результаты вложений в SOC UI.
- [ ] Сделать screenshot Email + multiple attachments.
- [ ] Завершить до DEEP-AUTO.

## EMAIL-AUTO-ATTACHMENT — следующий этап

- [ ] Создать synthetic EML + PDF.
- [ ] Проверить полный автоматический Email attachment pipeline.
- [ ] Сделать screenshot.
- [ ] Завершить до DEEP-AUTO.

## EMAIL-AUTO-ATTACHMENT — сразу после MSG-AUTO-B

- [ ] Создать synthetic EML с PDF-вложением.
- [ ] Передать EML через Collector Stub.
- [ ] Подтвердить извлечение PDF из EML.
- [ ] Подтвердить запуск существующего PDF Fast Analyzer.
- [ ] Проверить structural / MiniLM / URL анализ PDF.
- [ ] Проверить влияние PDF на итоговый Email risk.
- [ ] Проверить privacy-safe attachment_results.
- [ ] Не сохранять исходный PDF и извлечённый текст.
- [ ] Показать EML + PDF result в SOC UI.
- [ ] Сделать screenshot автоматического Email с PDF-вложением.
- [ ] Завершить до DEEP-AUTO.


## DEEP-AUTO — автоматический Deep

- [ ] Использовать существующий DeepRecommendation.
- [ ] В ручном режиме оставить запуск Deep пользователю.
- [ ] В автоматическом режиме запускать Deep по policy.
- [ ] LOW без сильных сигналов не отправлять в Deep.
- [ ] MEDIUM / ambiguous рассматривать для Auto Deep.
- [ ] analysis_limited + suspicious signals рассматривать для Auto Deep.
- [ ] strongly_recommended автоматически запускать.
- [ ] Сильный HIGH TI / structural signal не должен ждать Deep.
- [ ] Deep не должен отменять сильный независимый Fast/TI signal.
- [ ] Сохранять deep_triggered.
- [ ] Сохранять deep_trigger_reasons.
- [ ] Не складывать Deep score в Final Risk до VAL-1.
- [ ] Uncertain Deep отправлять в SOC Review.
- [ ] Добавить regression tests.

## DEEP-AUTO

- [ ] Изучить существующий ручной PDF Deep pipeline.
- [ ] Переиспользовать существующий Deep Analyzer без дублирования.
- [ ] Реализовать Automatic Deep Policy.
- [ ] LOW + полный анализ + нет сильных причин → Deep не запускать.
- [ ] Неоднозначный MEDIUM → Auto Deep.
- [ ] analysis_limited + подозрительные признаки → Auto Deep.
- [ ] Сильный независимый HIGH не должен ждать Deep.
- [ ] Сохранять deep_triggered.
- [ ] Сохранять deep_trigger_reasons.
- [ ] Создавать отдельный automatic Deep job.
- [ ] Не смешивать Routing / Fast / Deep score.
- [ ] Сделать запуск идемпотентным.
- [ ] Подключить Auto Deep после Messenger PDF Fast.
- [ ] Показать Fast и Deep отдельно в SOC UI.
- [ ] Добавить regression tests.
- [ ] Проверить реальный automatic flow.
- [ ] Сделать screenshot Auto Deep.

## EML-DEEP — позже

- [ ] Deep для PDF-вложений внутри автоматического EML.
- [ ] Не запускать повторный Deep для обычного body письма.
- [ ] Связать Email → attachment → Deep result.

## DEEP-AUTO-A — Automatic Deep Policy

- [x] Существующий Deep Recommendation изучен.
- [x] Существующий Deep worker изучен.
- [x] DeepDocumentAnalysisRecord изучен.
- [x] SecurityEvent уже содержит deep_triggered.
- [x] SecurityEvent уже содержит deep_trigger_reasons.
- [ ] Разрешить Deep worker использовать automatic PDF Fast как источник.
- [ ] Сохранить ограничение manual Deep только для mode=fast.
- [ ] Создать отдельную Automatic Deep Policy.
- [ ] LOW clean → no Auto Deep.
- [ ] MEDIUM ambiguous → Auto Deep.
- [ ] HIGH text/NLP-driven → Auto Deep.
- [ ] analysis_limited + MEDIUM/HIGH → Auto Deep.
- [ ] NLP conflict → Auto Deep.
- [ ] JavaScript / Launch / structural >= 60 → не требовать Auto Deep.
- [ ] URL >= 60 → не требовать Auto Deep.
- [ ] Не смешивать Fast и Deep risk.
- [ ] Regression tests.
- [ ] Полный pytest.

## DEEP-AUTO-B — Automatic execution

- [ ] Вызывать policy после automatic PDF Fast.
- [ ] Создавать отдельный Deep child job.
- [ ] Сохранять deep_triggered.
- [ ] Сохранять privacy-safe deep_trigger_reasons.
- [ ] Не создавать второй Deep при повторном событии.
- [ ] Использовать существующий run_pdf_deep_job().
- [ ] Сохранить отдельный DeepDocumentAnalysisRecord.
- [ ] Проверить реальный Messenger → PDF Fast → Auto Deep.
- [ ] Показать Fast и Deep отдельно в SOC UI.
- [ ] Сделать screenshot Auto Deep.

## Затем

- [ ] DECISION Policy.
- [ ] SOC Review.
- [ ] Позже EML-DEEP для PDF внутри автоматического EML.
## DECISION — политика принятия решений

- [ ] Создать Decision Policy.
- [ ] Разделить routing / Fast / Deep.
- [ ] Ввести allowed.
- [ ] Ввести soc_review.
- [ ] Ввести action_required.
- [ ] Техническую ошибку не считать HIGH phishing risk.
- [ ] Сохранять decision.
- [ ] Сохранять decision_reasons.
- [ ] Добавить regression tests.


## SOC-UI-B — полноценный Security / SOC интерфейс

- [ ] Создать очередь SOC Review.
- [ ] Показывать Fast и Deep раздельно.
- [ ] Показывать причины Routing.
- [ ] Показывать причины Auto Deep.
- [ ] Показывать Decision Policy.
- [ ] Добавить подробную страницу Security Event.
- [ ] Добавить журнал автоматических событий.
- [ ] Добавить privacy-safe журнал ручных проверок сотрудников.
- [ ] MEDIUM / HIGH manual checks эскалировать по политике.
- [ ] Переработать /admin в Security / System.


## AUTH — роли и доступ

- [ ] Реализовать настоящую аутентификацию.
- [ ] Реализовать роль employee.
- [ ] Реализовать роль security.
- [ ] Employee видит собственные ручные проверки.
- [ ] Employee не видит общий корпоративный поток.
- [ ] Security видит Security Events.
- [ ] Security видит SOC Review.
- [ ] Security видит privacy-safe журнал manual checks.
- [ ] Ограничить /security/* на сервере.
- [ ] Заменить anonymous UUID ownership реальными пользователями после внедрения AUTH.


## ARTIFACTS — управляемое хранение артефактов

- [ ] Спроектировать полноценный artifact_id / artifact_ref lifecycle.
- [ ] Создать контролируемое временное хранилище.
- [ ] Убрать 15 минут как архитектурное правило.
- [ ] Сделать retention policy конфигурируемой.
- [ ] Не хранить артефакты дольше необходимого.
- [ ] Связать Event → Artifact → AnalysisJob.
- [ ] Auto Deep должен получать artifact по artifact_ref.
- [ ] Заменить demo collector:// resolver промышленным адаптером только при необходимости.


## EML-DEEP

- [ ] Подключить Deep к конкретному PDF-вложению EML.
- [ ] Не запускать отдельный Deep для body EML.
- [ ] Body EML продолжает использовать обычную mDeBERTa.
- [ ] PDF attachment использует Fast MiniLM.
- [ ] При необходимости PDF attachment получает Deep mDeBERTa.
- [ ] Проверять точное соответствие attachment по SHA-256.
- [ ] Показывать Deep внутри конкретного attachment report.
- [ ] Добавить privacy regression tests.


## DOCX / XLSX

- [ ] Реализовать DOCX Analyzer.
- [ ] Реализовать XLSX Analyzer.
- [ ] Исследовать DOCM / XLSM.
- [ ] Исследовать макросы.
- [ ] Передавать URL в URL Analyzer.
- [ ] Передавать текст в Document Text Analyzer.
- [ ] При необходимости использовать Fast / Deep архитектуру.


## VAL-1 — обязательная валидация

- [ ] Подготовить размеченные legitimate / phishing URL.
- [ ] Подготовить legitimate / phishing Text.
- [ ] Подготовить legitimate / phishing EML.
- [ ] Подготовить legitimate / phishing PDF.
- [ ] Подготовить Messenger scenarios.
- [ ] Зафиксировать ожидаемый класс.
- [ ] Собрать final scores.
- [ ] Собрать component scores.
- [ ] Рассчитать TP / TN / FP / FN.
- [ ] Рассчитать precision / recall / F1.
- [ ] Проанализировать false positives.
- [ ] Проанализировать false negatives.
- [ ] Проверить low / medium / high thresholds.
- [ ] Проверить routing threshold.
- [ ] Проверить Auto Deep policy.
- [ ] Сравнить MiniLM Fast и mDeBERTa Deep.
- [ ] Использовать несколько прогонов времени и медиану.
- [ ] Не менять пороги без результатов эксперимента.
- [ ] Зафиксировать результаты для диплома.


## UI / UX backlog

- [ ] Унифицировать пагинацию URL / Text / Email / File.
- [ ] Не показывать пагинацию при одной странице.
- [ ] Финально переработать верхнюю навигацию.
- [ ] Разделить Employee и Security navigation.
- [ ] Отображать пользовательское время в Europe/Moscow.
- [ ] Продолжать хранить время в БД в UTC.
- [ ] Выполнить финальный responsive redesign.
- [ ] Проверить URL / Text / EML / File reports визуально.
- [ ] Сгруппировать одинаковые privacy-safe URL в EML history.
- [ ] Проверить SPF / DKIM / DMARC persistence.
- [ ] Проверить registered domains From / Reply-To / Return-Path.
- [ ] Повторно проверить legitimate EML.
- [ ] Проверить privacy EML → PDF.
- [ ] Проверить privacy Deep PDF.
- [ ] Унифицировать risk/status cards.
- [ ] Определить финальный состав Security / System pages.


## Infrastructure backlog

- [ ] Оценить SQLite → PostgreSQL ближе к финалу.
- [ ] Не выполнять миграцию только ради названия технологии.
- [ ] При необходимости добавить Alembic.
- [ ] Зафиксировать ограничения BackgroundTasks.
- [ ] Оценить Celery + Redis / RabbitMQ.
- [ ] При наличии времени подготовить Docker.
- [ ] Подготовить requirements / environment.
- [ ] Подготовить воспроизводимый дипломный стенд.


## Diploma / documentation

- [ ] Зафиксировать два режима системы: manual / automatic.
- [ ] Описать Analysis Module как серверное приложение, а не только web page.
- [ ] Описать collector_stub как внешний относительно Analysis Module эмулятор.
- [ ] Не утверждать наличие реального Exchange / Teams.
- [ ] Описать synthetic / anonymized fixtures.
- [ ] Разграничить transport normalization и security preprocessing.
- [ ] Описать routing_risk_score отдельно от phishing risk.
- [ ] Описать повторное использование общего аналитического ядра.
- [ ] Описать Fast / Deep / Decision Policy.
- [ ] Описать роли employee / security.
- [ ] Описать security_events и analysis_jobs и их назначение.
- [ ] Описать SQLite как БД экспериментального прототипа.
- [ ] PostgreSQL / Celery / Redis / Docker указывать только как возможное развитие, если не реализованы.
- [ ] Сопоставить итоговую систему с разделом 2.3 НИР-3.


## DEMO / SCREENSHOTS — контрольные точки

- [ ] Backend Routing: сохранить технический скриншот 75 / 30 / 0.
      Назначение: доказательство работы Routing Service при тестировании.

- [ ] SOC-UI-A: сделать основной скриншот страницы Security Events.
      Назначение: показать автоматический поток Email + Messenger в интерфейсе.

- [ ] MSG-AUTO: сделать скриншот Routing → Fast Analysis.
      Назначение: показать, что Routing только отбирает сообщения, а phishing risk рассчитывается отдельно.

- [ ] EMAIL + PDF: сделать скриншот автоматического EML с PDF-вложением.
      Назначение: показать анализ вложений корпоративной почты.

- [ ] DEEP-AUTO: сделать скриншот автоматической эскалации Fast → Deep.
      Назначение: показать двухуровневый анализ.

- [ ] DECISION / SOC Review: сделать скриншот события с итоговым решением.
      Назначение: показать цикл обнаружения и реагирования.

- [ ] AUTH: сделать скриншоты Employee и Security interfaces.
      Назначение: показать ролевое разделение.

## DEMO / SCREENSHOTS — дополнение

- [ ] Messenger attachment scenario: сделать скриншот после MSG-AUTO.
      Назначение: показать, что вложение от известного коллеги не считается автоматически безопасным и передаётся в File Analyzer.

























































# ROADMAP — Phishing Analysis System

Актуализировано: 27.09.2026

Этот файл консолидирует фактическое состояние проекта из актуального кода, последнего handoff и старого ROADMAP. При расхождении приоритет: актуальный код → подтверждённое состояние handoff → старые пункты roadmap.

## Статусы

- [x] завершено и присутствует в текущем проекте;
- [~] реализовано в основном, но требуется текущая end-to-end/демонстрационная проверка или UI-завершение;
- [ ] не начато / backlog.

---

## 0. Зафиксированные правила проекта

- [x] Ручной и автоматический режимы существуют параллельно и используют общее аналитическое ядро.
- [x] Основные automatic-каналы дипломного стенда: corporate Email и corporate Messenger.
- [x] Routing отделён от phishing risk и не складывается с Fast risk.
- [x] Fast и Deep — отдельные результаты; их score не складываются арифметически.
- [x] Deep не отменяет сильный независимый Fast/TI/structural/URL signal.
- [x] LOW/MEDIUM/HIGH для PDF Fast: 0–24 / 25–59 / 60–100.
- [x] Текущие подробные URL/Text/EML/File reports считаются стабильными и без отдельной причины не переписываются.
- [x] Privacy-safe storage: не хранить raw message/body, исходный PDF, извлечённый raw text, full URL/path/query и Deep fragment text.
- [x] SQLite и FastAPI BackgroundTasks остаются допустимыми компонентами прототипа.
- [x] Collector Stub не рассчитывает phishing risk; он только имитирует внешний Collection Module и формирует NormalizedEvent.
- [x] Финальные бизнес-роли: employee и security. Отдельная обязательная administrator-role не вводится.

---

## 1. Базовое аналитическое ядро — завершено

### URL Analyzer

- [x] Нормализация, Unicode/Punycode, heuristics и brand impersonation.
- [x] Logistic Regression URL ML.
- [x] Local Threat Intelligence.
- [x] Google Safe Browsing v5.
- [x] URL Risk Engine.
- [x] Privacy-safe persistence/history.

### Text Analyzer

- [x] Heuristics социальной инженерии.
- [x] mDeBERTa multilingual NLP.
- [x] URL extraction → URL Analyzer.
- [x] Text Risk Engine.
- [x] Privacy-safe history/report.

### EML Analyzer

- [x] Safe EML parser.
- [x] Header analysis и SPF/DKIM/DMARC из существующих заголовков.
- [x] Body → Text Analyzer.
- [x] URL/href → URL Analyzer.
- [x] Attachment metadata analysis.
- [x] PDF attachment → существующий PDF Fast Analyzer.
- [x] Email Risk Engine.
- [x] Privacy-safe EML history/report.

### PDF Analyzer — Fast

- [x] Safe `pypdf` parsing.
- [x] Structural analysis: JavaScript / OpenAction / Additional Actions / Launch / embedded files.
- [x] URL extraction → URL Analyzer.
- [x] Fast Document NLP на multilingual MiniLM.
- [x] File/PDF Risk Engine.
- [x] Privacy-safe PDF history/report.

### PDF Analyzer — Manual Deep

- [x] Deep mDeBERTa по выбранным фрагментам.
- [x] Deep Fragment Selector.
- [x] Отдельный Deep AnalysisJob с `parent_job_id`.
- [x] Отдельный DeepDocumentAnalysisRecord.
- [x] Fast result не перезаписывается Deep.
- [x] Manual repeat-upload + SHA/size/type/source verification.
- [x] Deep Recommendation Service: optional / recommended / strongly_recommended.
- [x] Deep UI для standalone/manual PDF.

---

## 2. Пользовательский manual flow — завершено

- [x] Anonymous UUID browser session + HttpOnly cookie.
- [x] `analysis_jobs`.
- [x] URL / Text / EML / File manual jobs.
- [x] `/my-checks` и detail job.
- [x] queued / running / completed / failed.
- [x] Polling.
- [x] Ownership separation.
- [x] Rich manual reports закреплены.

---

## 3. Automatic architecture — завершённая база

### ARCH-1 — Normalized Event Contract

- [x] `NormalizedEvent`.
- [x] Email event.
- [x] Corporate Messenger event.
- [x] ArtifactReference.
- [x] Strict validation / schema_version / timezone-aware occurred_at.

### ARCH-2 — Intake API

- [x] `POST /api/v1/intake/events`.
- [x] HTTP 202.
- [x] Email/Messenger validation.
- [x] Reject risk/verdict from Collection Module.

### ARCH-3 — Security Event Persistence

- [x] `SecurityEventRecord`.
- [x] Idempotent `event_id`.
- [x] Routing fields.
- [x] Fast fields.
- [x] Auto Deep fields: `deep_triggered`, `deep_trigger_reasons`.
- [x] Decision fields зарезервированы под будущую Decision Policy.
- [x] Privacy-safe storage.

### ARCH-4 — Collector Stub

- [x] Email fixture → NormalizedEmailEvent.
- [x] Messenger JSON → NormalizedMessengerEvent.
- [x] Stable UUID5 event IDs.
- [x] Artifact references.
- [x] Dry-run и Collector → Intake.

---

## 4. Automatic Email — Fast pipeline завершён

- [x] EML artifact resolver.
- [x] SHA-256 / size / path verification.
- [x] Automatic Email AnalysisJob.
- [x] Existing `analyze_email()` reused.
- [x] Fast score/level → SecurityEvent.
- [x] Idempotent repeated event.

### EMAIL-AUTO-ATTACHMENT — Fast завершён

- [x] Synthetic EML с несколькими вложениями существует.
- [x] `legitimate_with_multiple_attachments.eml`.
- [x] `meeting_agenda.pdf`.
- [x] `security_notice.pdf`.
- [x] `notes.txt`.
- [x] EML parser извлекает attachment payloads в память.
- [x] PDF определяется по содержимому и идёт в существующий PDF Fast Analyzer.
- [x] Два PDF анализируются отдельно; TXT не передаётся PDF Analyzer.
- [x] Attachment risk использует strongest/max signal, а не сумму.
- [x] Privacy-safe `attachment_results` сохраняются.
- [x] Security UI умеет показывать attachment breakdown.
- [x] Есть regression tests EML/PDF/multiple attachments и privacy-safe view.

> Важно: это **Fast-анализ PDF-вложений Email**, а не EML-DEEP. Automatic Deep для PDF внутри EML ещё не реализован.

---

## 5. Automatic Messenger — Routing/Fast завершены

### MSG-ROUTING

- [x] Routing Service.
- [x] Threshold 30.
- [x] First contact / external sender / URL / attachment / credentials / urgency / finance / interaction gap.
- [x] Known colleague не считается автоматически safe.
- [x] `routing_risk_score` не является phishing probability.

### MSG-AUTO-A — Text

- [x] `analysis_required` → automatic Text AnalysisJob.
- [x] `filtered` не запускает тяжёлый NLP.
- [x] Existing Text Analyzer reused.
- [x] First-contact runtime scenario.
- [x] Compromised-colleague runtime scenario.
- [x] Normal colleague remains filtered.

### MSG-AUTO-B — PDF Fast

- [x] Synthetic known colleague + PDF fixture.
- [x] Attachment является Routing signal.
- [x] Messenger artifact resolver.
- [x] SHA-256 / size / path verification.
- [x] Automatic File AnalysisJob.
- [x] Text primary + PDF child hierarchy.
- [x] Existing `run_pdf_fast_job()` reused.
- [x] Text Fast и PDF Fast не складываются.
- [x] Runtime known_colleague_attachment: PDF Fast LOW.
- [x] SOC UI показывает Text и PDF отдельно.

---

# 6. ТЕКУЩИЙ ЭТАП — DEEP-AUTO

## DEEP-AUTO-A — Automatic Deep Policy — завершено

- [x] Existing Deep Recommendation reused.
- [x] Existing Deep worker reused; дублирующий Deep Analyzer не создан.
- [x] Automatic PDF Fast разрешён как source для Deep worker.
- [x] Manual endpoint по-прежнему не позволяет пользователю запускать Deep для automatic security jobs.
- [x] LOW clean → no Auto Deep.
- [x] Ambiguous MEDIUM → Auto Deep.
- [x] HIGH text/NLP-driven → Auto Deep при policy/recommendation.
- [x] `analysis_limited` + достаточный Fast risk → Auto Deep.
- [x] NLP conflict может вызвать Auto Deep.
- [x] JavaScript / Launch / structural >= 60 не требуют Deep для подтверждения.
- [x] URL >= 60 не требует Deep для подтверждения.
- [x] Fast и Deep risk остаются отдельными.
- [x] Unit tests Automatic Deep Policy существуют.

## DEEP-AUTO-B — Automatic execution — завершено на backend

- [x] Policy вызывается после successful automatic Messenger PDF Fast.
- [x] Создаётся отдельный Deep child AnalysisJob.
- [x] `parent_job_id` связывает Deep с PDF Fast.
- [x] `deep_triggered` сохраняется в SecurityEvent.
- [x] `deep_trigger_reasons` сохраняются privacy-safe.
- [x] Deep creation идемпотентна: второй Deep job для того же Fast job не создаётся.
- [x] Existing `run_pdf_deep_job()` reused.
- [x] DeepDocumentAnalysisRecord сохраняется отдельно.
- [x] Automatic pipeline использует resolved collector artifact bytes, а не manual 15-minute handoff.
- [x] Deep failure не превращается автоматически в HIGH phishing risk и не удаляет Fast result.
- [x] Backend regression/unit tests существуют.

## DEEP-AUTO-C — CURRENT / НАЧИНАЕМ ОТСЮДА

Цель: доказать работу уже написанной логики в полном runtime-потоке, а не только тестами.

### Новый deterministic scenario

- [ ] Добавить отдельный Messenger fixture `auto_deep_medium_pdf.json` (рабочее имя).
- [ ] Добавить отдельный PDF fixture `auto_deep_medium.pdf`.
- [ ] Не изменять существующий `known_colleague_attachment` LOW-scenario.
- [ ] Новый PDF должен содержать ровно один embedded file.
- [ ] Не добавлять JavaScript.
- [ ] Не добавлять Launch.
- [ ] Не добавлять strong URL.
- [ ] Минимизировать/убрать текст, способный дать сильный NLP Fast signal.

### Ожидаемый Fast result

- [ ] `embedded_file_count = 1`.
- [ ] `structural_score = 25`.
- [ ] `text_score < 25`.
- [ ] `url_score < 25`.
- [ ] `final_score = 25`.
- [ ] `risk_level = MEDIUM`.

### Ожидаемый Auto Deep result

- [ ] Automatic Deep Policy возвращает trigger.
- [ ] Создаётся Deep child job.
- [ ] Existing mDeBERTa Deep worker реально запускается.
- [ ] Создаётся отдельный DeepDocumentAnalysisRecord.
- [ ] `SecurityEvent.deep_triggered = true`.
- [ ] `SecurityEvent.deep_trigger_reasons` не пуст.
- [ ] Повторная доставка события не создаёт второй Deep job.
- [ ] Проверить итоговую hierarchy AnalysisJob.

### Runtime verification

- [ ] Запустить FastAPI: `python -m uvicorn app.main:app`.
- [ ] Отправить новый Messenger fixture через Collector Stub.
- [ ] Проверить SecurityEvent в БД/UI.
- [ ] Проверить PDF Fast job.
- [ ] Проверить Deep child job.
- [ ] Проверить DeepDocumentAnalysisRecord.
- [ ] Выполнить targeted regression tests.
- [ ] Выполнить полный `python -m pytest`.

---

## 7. СРАЗУ ПОСЛЕ DEEP-AUTO-C — Security UI для Deep

- [ ] В `/security/events` показать `deep_triggered` понятным образом.
- [ ] Показать privacy-safe `deep_trigger_reasons`.
- [ ] Найти Deep child job для PDF Fast job.
- [ ] Показать Deep status.
- [ ] Показать Deep decision / score / probability в отдельном блоке.
- [ ] Не смешивать Fast score и Deep score.
- [ ] Не заменять PDF Fast MEDIUM итогом Deep.
- [ ] Добавить regression tests Security UI.
- [ ] Сделать контрольный screenshot: Messenger → PDF Fast MEDIUM → Auto Deep → Deep result.

---

## 8. ПОСЛЕ AUTO DEEP — DECISION Policy

- [ ] Создать Decision Policy service.
- [ ] Разделить Routing / Fast / Deep / Decision.
- [ ] `allowed` для достаточного clean/low результата.
- [ ] `soc_review` для ambiguous / uncertain / conflicting результатов.
- [ ] `action_required` для сильных независимых threat signals согласно принятой политике.
- [ ] Technical analyzer error не считать HIGH phishing risk.
- [ ] Ввести отдельное error/review поведение.
- [ ] Сохранять `decision`.
- [ ] Сохранять privacy-safe `decision_reasons`.
- [ ] Regression tests.
- [ ] Показать Decision в Security UI.
- [ ] Сделать screenshot Decision / SOC Review scenario.

---

## 9. EML-DEEP — позже, отдельный этап

> Этот этап **ещё не реализован**. До него не переходим, пока Messenger Auto Deep не закрыт и Decision Policy не стабилизирована согласно текущему плану.

- [ ] Подключить Auto Deep к конкретному PDF-вложению automatic Email Event.
- [ ] Не запускать отдельный Deep для обычного EML body; body продолжает использовать обычный Text/mDeBERTa flow.
- [ ] PDF attachment: Fast MiniLM → Automatic Deep Policy → при необходимости Deep mDeBERTa.
- [ ] Связать Email Event → attachment → PDF Fast job/result → Deep job/result.
- [ ] Проверять exact attachment identity по SHA-256/size/type.
- [ ] Не путать несколько PDF-вложений одного письма.
- [ ] Показывать Deep внутри конкретного attachment report.
- [ ] Privacy regression tests.
- [ ] End-to-end Collector → Intake → Email → PDF Fast → Auto Deep.
- [ ] Screenshot EML + PDF Deep.

---

## 10. SOC-UI-B / Security workflow

- [ ] Подробная страница Security Event.
- [ ] SOC Review queue.
- [ ] Причины Routing.
- [ ] Fast и Deep раздельно.
- [ ] Причины Auto Deep.
- [ ] Decision Policy.
- [ ] Privacy-safe corporate event journal.
- [ ] Позже — policy для escalation manual MEDIUM/HIGH checks.

---

## 11. AUTH — позже

- [ ] Реальная authentication.
- [ ] `employee` role.
- [ ] `security` role.
- [ ] Employee видит собственные manual checks.
- [ ] Employee не видит общий corporate Security stream.
- [ ] Security видит Security Events / SOC Review.
- [ ] Ограничить `/security/*` server-side.
- [ ] После AUTH заменить anonymous ownership реальным user identity там, где это требуется.

---

## 12. ARTIFACT lifecycle — backlog

- [ ] Управляемый `artifact_id` / `artifact_ref` lifecycle.
- [ ] Контролируемое временное хранилище.
- [ ] Configurable retention policy.
- [ ] Event → Artifact → AnalysisJob linkage.
- [ ] Убрать manual 15-minute handoff как архитектурное ограничение при переходе к production-like реализации.
- [ ] Collector resolver оставить demo-адаптером, не выдавать его за enterprise storage.

---

## 13. Дополнительные File Analyzers — backlog

### DOCX

- [ ] Safe DOCX/DOCM parsing.
- [ ] Text / URLs / relationships.
- [ ] Embedded objects / VBA signals.
- [ ] Fast MiniLM.
- [ ] Optional Deep mDeBERTa.
- [ ] EML integration.

### XLSX

- [ ] Safe XLSX/XLSM parsing.
- [ ] Text / formulas / URLs / relationships.
- [ ] VBA / embedded objects.
- [ ] Fast MiniLM.
- [ ] Optional Deep mDeBERTa.
- [ ] EML integration.

---

## 14. Validation — отдельная последующая работа

- [ ] Labeled URL/Text/EML/PDF/Messenger sets.
- [ ] TP / TN / FP / FN.
- [ ] Precision / Recall / F1.
- [ ] False positives / false negatives.
- [ ] Проверка LOW/MEDIUM/HIGH thresholds.
- [ ] Проверка Routing threshold.
- [ ] Проверка Auto Deep policy.
- [ ] Сравнение MiniLM Fast и mDeBERTa Deep.
- [ ] Несколько timing runs + median.
- [ ] Не менять пороги до экспериментальной проверки.

Примечание по учебному плану: тестирование/оценку эффективности не включать в НИР-4 как отдельную главу; количественная оценка относится к следующей проектно-технологической практике.

---

## 15. UI / UX backlog

- [ ] UI time → Europe/Moscow; DB time остаётся UTC.
- [ ] Pagination cleanup.
- [ ] Финально унифицировать navigation.
- [ ] Чётко разделить Employee / Security navigation.
- [ ] Responsive redesign после завершения функционала.
- [ ] Финальная проверка privacy presentation EML/PDF/Deep.
- [ ] Не переделывать rich manual reports без необходимости.

---

## 16. Infrastructure backlog

- [ ] Оценить SQLite → PostgreSQL ближе к финалу.
- [ ] Alembic при реальной необходимости миграций.
- [ ] Durable queue/worker вместо in-process BackgroundTasks для production-like deployment.
- [ ] Redis/Celery/RabbitMQ — только если действительно внедряются.
- [ ] Docker/Compose — только если реально используется.
- [ ] Reverse proxy + HTTPS — deployment stage.
- [ ] Reproducible environment/requirements.

---

## 17. Diploma / documentation

- [ ] Описать manual + automatic modes.
- [ ] Описать Collector Stub как внешний эмулятор Collection Module.
- [ ] Не утверждать наличие реального Exchange/Teams integration.
- [ ] Описать NormalizedEvent / Intake / SecurityEvent / AnalysisJob.
- [ ] Описать Routing → Fast → optional Deep → Decision.
- [ ] Описать privacy-safe persistence.
- [ ] Описать employee/security roles.
- [ ] SQLite указывать как БД экспериментального прототипа.
- [ ] PostgreSQL/Celery/Redis/Docker указывать только как future work, пока они не внедрены.

---

# Ближайшая последовательность работ — АКТУАЛЬНАЯ

1. **DEEP-AUTO-C:** добавить deterministic Messenger PDF fixture с `embedded_file_count=1` и получить PDF Fast = 25 MEDIUM.
2. Прогнать полный runtime: **Messenger → Routing → PDF Fast MEDIUM → Auto Deep → Deep child job → DeepDocumentAnalysisRecord**.
3. Проверить `deep_triggered` и `deep_trigger_reasons`, job hierarchy и идемпотентность.
4. Довести `/security/events` до отображения Auto Deep reason/status/result.
5. Сделать контрольный screenshot Auto Deep.
6. Реализовать **Decision Policy**.
7. После стабилизации Decision/SOC flow перейти к **EML-DEEP** для конкретных PDF-вложений automatic Email.
8. Затем SOC-UI-B / AUTH / artifact lifecycle по необходимости.
9. DOCX/XLSX — после стабилизации основного PDF/Email/Messenger pipeline.
10. Validation, UI polish, infrastructure и дипломное оформление — отдельными последующими этапами.

---

# Точная стартовая точка следующей сессии

**Мы начинаем с DEEP-AUTO-C.**

Уже написаны и остаются неизменными без причины:

- `app/services/automatic_deep_policy_service.py`;
- `app/services/automatic_pdf_deep_job_service.py`;
- `app/services/automatic_messenger_file_analysis_job_service.py`;
- существующий manual/automatic Deep worker;
- `known_colleague_attachment.json` + `known_colleague_attachment.pdf` как LOW regression scenario.

Следующее изменение должно быть локальным: добавить **новый** Messenger scenario + **новый** PDF fixture для deterministic MEDIUM. После этого ничего нового архитектурно не проектируем — запускаем существующий pipeline и проверяем его end-to-end.



























