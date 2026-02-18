FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Установка зависимостей
RUN pip install --upgrade pip

# Копирование файлов для установки пакета
COPY pyproject.toml README.md .

# Установка зависимостей проекта
RUN pip install .

# Копирование исходного кода
COPY . .

# Создание не-root пользователя для безопасности
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Простая проверка здоровья — импорт модулей
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "from src.db.pool import create_pool; from src.db.repository import VideoRepository; print('OK')" || exit 1

CMD ["python", "-m", "src.main"]
