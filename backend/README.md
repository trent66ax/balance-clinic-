# Backend клиники «Баланс»

FastAPI + SQLAlchemy + PostgreSQL (psycopg 3). SQLite остаётся доступен для локальной
разработки и переноса старых данных.

**Запуск на Ubuntu Server в Docker, перенос SQLite и резервные копии:**
[`../deploy/README.md`](../deploy/README.md).

## Локальная разработка

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Создайте локальный `.env` (он не должен попадать в Git):

```dotenv
DATABASE_URL=sqlite:///./clinic.db
ADMIN_EMAIL=admin@balance.kg
ADMIN_PASSWORD=your-unique-password-at-least-12-characters
SECRET_KEY=your-unique-random-signing-key-at-least-32-characters
CORS_ORIGINS=http://localhost:8443
```

```bash
uvicorn app.main:app --env-file .env --reload --port 8000
```

`--env-file` обязателен для загрузки этого файла: сам `config.py` его не читает.
Для новой SQLite-базы в режиме development таблицы создаются автоматически.
У готовой базы пароль администратора **не меняется** от редактирования `ADMIN_PASSWORD`.
Смена пароля: `python -m app.manage reset-password admin@balance.kg` в окружении,
где заданы те же переменные подключения.

## PostgreSQL и миграции

Можно задать `DATABASE_URL=postgresql+psycopg://user:password@host:5432/balance`
либо отдельные `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`. Отдельные переменные безопаснее для паролей со спецсимволами.
`DATABASE_URL`, если задан, имеет приоритет. Не указывайте `localhost` для другой
Docker-службы: используйте её имя, в готовом Compose это `db`.

```bash
# Переменные должны быть экспортированы в окружение перед этими командами.
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Для PostgreSQL нет автоматического `create_all`: сначала выполняются версионные
миграции. В Docker это делает отдельная служба `migrate` перед запуском backend.
Не запускайте начальную миграцию поверх старой SQLite-базы; используйте перенос,
описанный в инструкции для Ubuntu.

## Маршруты и роли

- `/api` → `/api/docs` — Swagger UI; `/api/redoc` — ReDoc.
- `/api/openapi.json` — схема; `/api/health` проверяет доступность БД.
- Публичные: `/api/doctors`, `/api/specialties`, `POST /api/appointments`.
- Вход: `POST /api/auth/login`, затем заголовок `Authorization: Bearer ...`.
- `admin`: заявки, создание сотрудников, пользователи и журнал аудита.
- `registrar`: просмотр заявок и изменение статуса.
- `doctor`: роль зарезервирована; доступ к заявкам пока не предоставлен.

В `users` хранятся bcrypt-хеши, не открытые пароли. Таблица `appointments` содержит
контактные данные клиентов и заявки. Отдельных кабинетов пациентов и медицинских
карт в текущем приложении нет.

## Проверки

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

По умолчанию используется временная SQLite-база. Для интеграционных проверок
миграций и переноса создайте **отдельную пустую PostgreSQL-базу** с именем,
оканчивающимся на `_test`, и передайте подключение через `TEST_DATABASE_URL`.
Тесты откажутся использовать непустую базу; тестовая схема после проверки удаляется.
Не используйте рабочую базу или её подключение.
