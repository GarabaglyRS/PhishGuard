from fastapi import APIRouter


router = APIRouter(tags=["Состояние системы"])


@router.get(
    "/health",
    summary="Проверить работоспособность приложения",
)
async def health_check() -> dict[str, str]:
    """
    Возвращает техническую информацию о состоянии приложения.

    Позже этот адрес сможет использоваться для контроля того,
    что сервер запущен и готов принимать запросы.
    """
    return {
        "status": "ok",
        "application": "phishing-analysis-system",
        "version": "0.1.0",
    }