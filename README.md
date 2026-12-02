# Phishing Analysis System

Программный прототип модуля анализа фишинговых угроз.

## Планируемые функции

- анализ URL-адресов;
- анализ текстовых сообщений;
- анализ электронных писем EML;
- машинное обучение;
- эвристические проверки;
- Threat Intelligence;
- веб-интерфейс;
- интеграция с Mattermost.

## Запуск

```powershell
python -m uvicorn app.main:app --reload
