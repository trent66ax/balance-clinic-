# Ubuntu Server: Docker + PostgreSQL

Готовый комплект для существующего React + FastAPI проекта. Устанавливать PostgreSQL
через `apt` **не требуется**: он работает в отдельном контейнере на том же Ubuntu Server.
Эти файлы не меняют ваш существующий `docker-compose.yml` и не запускают сервер
на вашей виртуальной машине автоматически.

```text
Браузер → Ubuntu:3000 → frontend (nginx) → backend (FastAPI) → db (PostgreSQL 17)
                                                               ↓
                                                    постоянный Docker volume
```

Наружу опубликован только порт frontend. Порты PostgreSQL `5432` и FastAPI `8000`
не опубликованы. Приложение использует отдельную роль `balance_app`, без прав
суперпользователя, создания баз и управления ролями PostgreSQL. Роли приложения
`admin` и `registrar` хранятся в таблице `users` и не являются ролями PostgreSQL.

## 1. Подготовка

Скопируйте обновлённый проект на Ubuntu, сохранив старые Compose-файлы,
Dockerfile, nginx-конфиги, `.env`, Docker volumes и SQLite. Все команды ниже выполняются из папки, в которой лежат
`compose.postgres.yml`, `package.json` и `backend/`. Например:

```bash
cd /opt/balance
docker compose version
python3 --version
```

Нужен Docker Engine с Compose v2+ (`docker compose`), Python 3 для генерации секретов
и пользователь с правами запуска Docker. Не смешивайте команды старого
`docker-compose` v1 с новым форматом.

Сгенерируйте учётные данные **на Ubuntu**. Замените IP на адрес виртуальной машины:

```bash
python3 deploy/init_env.py --site-url http://192.168.1.50:3000
nano .env.postgres
```

Скрипт создаст файл с правами `600`: независимые случайные пароли PostgreSQL,
приложения, первого администратора и ключ JWT. При повторном запуске файл
**не перезаписывается**. Посмотрите `ADMIN_EMAIL` и `ADMIN_PASSWORD` в редакторе:
они понадобятся для `/admin`. Не присылайте этот файл в чат, не коммитьте и не
публикуйте. Шаблон полей: `deploy/postgres.env.example`.

`SITE_URL` — адрес сайта без `/api` или другого пути. При NAT VirtualBox с
пробросом хост-порта используйте адрес, который открываете в браузере.
`FRONTEND_PORT` — порт на самой Ubuntu. Для доступа из LAN оставьте
`FRONTEND_BIND=0.0.0.0`; для локального HTTPS reverse proxy можно поставить
`127.0.0.1`.

Проверка синтаксиса без печати секретов:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml config --quiet
```

## 2. Если база новая и старые данные переносить НЕ нужно

Если порт `3000` уже занят старым frontend, сначала остановите старые frontend и
backend **командой вашего существующего Compose-проекта**. Не удаляйте volumes.
Новый комплект имеет имя проекта `balance-postgres`, поэтому не заменяет старый
стек автоматически.

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml up -d --build
docker compose --env-file .env.postgres -f compose.postgres.yml ps -a
```

Порядок запуска: здоровая БД → миграции → backend → frontend.
Состояние `Exited (0)` у `migrate` — штатное, это одноразовая задача.
Первый запуск создаёт направления, врачей и администратора.

**Если нужны старые данные — вместо этого шага выполните следующий раздел,
не запускайте backend до импорта.** Он заполнит базу начальными данными, а
импорт намеренно отказывается перезаписывать непустые таблицы.

## 3. Перенос существующей SQLite без потери пользователей

Делайте перенос в окно обслуживания: остановите приём заявок в старый backend,
сохраните его Compose-файл и не удаляйте старые контейнеры/тома.

### Получить согласованную резервную копию SQLite

В папке **старого Compose-проекта** выполните команды ниже. В примере имена
сервисов `frontend` и `backend`; замените их, если у вас другие имена
(`docker compose config --services` покажет их).
Сначала остановите frontend и закройте прямой публичный доступ к старому API,
если он был опубликован отдельно.

```bash
docker compose stop frontend
mkdir -p backups
chmod 700 backups
docker compose exec -T backend python - <<'PY'
import sqlite3
from pathlib import Path
from sqlalchemy.engine import make_url
from app.config import DATABASE_URL

url = make_url(DATABASE_URL)
if url.get_backend_name() != "sqlite" or not url.database:
    raise SystemExit("Исходная база не SQLite: проверьте текущие настройки")
source = sqlite3.connect(Path(url.database).resolve().as_uri() + "?mode=ro", uri=True)
backup = sqlite3.connect("/tmp/clinic-before-postgres.db")
try:
    source.backup(backup)
finally:
    backup.close()
    source.close()
print("Согласованная копия SQLite создана")
PY
docker compose cp backend:/tmp/clinic-before-postgres.db ./backups/clinic-before-postgres.db
chmod 600 ./backups/clinic-before-postgres.db
docker compose stop backend
```

Используется SQLite Backup API, а не копирование открытого файла; это учитывает
незавершённый WAL. Скопируйте резервную копию в `backups/` обновлённого проекта,
если он находится в другой папке. Сохраните ещё одну копию вне виртуальной машины.

### Создать пустую PostgreSQL и перенести записи

Дальше команды выполняются из папки **обновлённого проекта**:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml up -d db
docker compose --env-file .env.postgres -f compose.postgres.yml run --build --rm migrate

docker compose --env-file .env.postgres -f compose.postgres.yml run --rm --no-deps \
  --user "$(id -u):$(id -g)" \
  -v "$(pwd)/backups/clinic-before-postgres.db:/source/clinic.db:ro" \
  migrate python -m app.import_sqlite /source/clinic.db

docker compose --env-file .env.postgres -f compose.postgres.yml up -d --build
```

Только если импорт завершился успешно, запускайте последнюю команду.
`--user` позволяет прочитать копию с правами `600`, не открывая персональные
данные всем пользователям, и не меняет пользователя постоянного backend.
Для rootless Docker привязка UID отличается; при ошибке доступа не делайте
`chmod 777`, проверьте mapping пользователя или используйте одноразовый
`--user 0:0` внутри rootless-контейнера с тем же read-only mount.

Переносятся пользователи, bcrypt-хеши паролей, роли, направления, врачи, заявки
и аудит. Сохраняются ID и связи, перенастраиваются последовательности ID.
Весь перенос выполняется транзакцией. Исходный файл доступен только для чтения.
Повторный импорт в непустую базу запрещён — существующие записи не затираются.
Если обнаружены некорректные связи, импорт отменяется; не удаляйте записи
вручную для обхода ошибки, сначала разберите исходные данные.

После переноса войдите с **прежним** email/паролем: начальные `ADMIN_*` не заменяют
импортированного администратора. При необходимости используйте смену пароля ниже.
Если вы уже запустили backend в новой PostgreSQL, не очищайте её наугад: для
импорта подготовьте отдельную пустую базу/том.

## 4. Проверка

```bash
curl -i http://127.0.0.1:3000/api/health
curl -i http://127.0.0.1:3000/api/doctors
```

Ожидается JSON: `{"ok":true}` и список врачей соответственно, не HTML главной
страницы. В браузере:

- `http://IP_UBUNTU:3000/` — сайт;
- `http://IP_UBUNTU:3000/admin` — вход сотрудников;
- `http://IP_UBUNTU:3000/api/docs` — документация;
- `http://IP_UBUNTU:3000/api/openapi.json` — схема OpenAPI.

Отправьте тестовую заявку через сайт, войдите в `/admin` и проверьте, что она
появилась. Перезапустите backend и убедитесь, что запись сохранилась:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml restart backend
```

Посмотреть только количество записей, без выгрузки персональных данных:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml exec db \
  sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) AS appointments FROM appointments; SELECT count(*) AS users FROM users;"'
```

При сбое:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml logs --tail=80 db migrate backend
```

Не публикуйте логи с персональными данными или секретами.
Для проксирования `/api/` в комплекте уже настроен nginx: префикс не отрезается,
а `/admin` получает React-приложение. Доступ по IP ВМ зависит от режима сети
VirtualBox (мост либо NAT с пробросом порта).

## 5. Учётные записи сотрудников

Создать регистратора (пароль вводится скрыто и не попадает в историю команд):

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml exec backend \
  python -m app.manage create-user registrar@balance.kg --role registrar
```

Сменить пароль администратора:

```bash
docker compose --env-file .env.postgres -f compose.postgres.yml exec backend \
  python -m app.manage reset-password admin@balance.kg
```

Редактирование `ADMIN_PASSWORD` в env **не меняет** пароль готовой учётной записи.
JWT выдаются на 8 часов; текущая реализация не отзывает уже выданные токены при
смене пароля. При подозрении на утечку также смените `SECRET_KEY` и пересоздайте
backend, чтобы завершить все старые JWT-сессии.

При первом запуске PostgreSQL пароли ролей фиксируются в volume. Последующее
изменение `POSTGRES_PASSWORD` в env само по себе не меняет пароль внутри БД;
ротацию выполняйте отдельно и согласованно. Не удаляйте volume для смены пароля.

## 6. Хранение, резервные копии и восстановление

Данные находятся в именованном томе `balance-postgres_postgres_data`. Обычный
`restart`, пересборка образов или `docker compose down` без `-v` их не удаляют.
**Не выполняйте `down -v`, `docker volume rm` или очистку volumes**: это удалит БД.
Volume не защищает от потери диска или виртуальной машины.

Создать резервную копию в `backups/` с правами `600`:

```bash
bash deploy/backup-postgres.sh
```

Скрипт использует `pg_dump` и проверяет, что архив читается `pg_restore`.
Копии содержат персональные данные и хеши: храните их зашифрованными и отдельно
от ВМ, настройте регулярный запуск и срок хранения. Копия в той же ВМ — не
защита от её потери.

Проверять восстановление безопаснее в **отдельную пустую базу**, не поверх рабочей:

```bash
# balance_restore должна быть новой: createdb откажется перезаписывать готовую базу.
docker compose --env-file .env.postgres -f compose.postgres.yml exec -T db \
  sh -c 'createdb -U "$POSTGRES_USER" -O "$APP_DB_USER" balance_restore'

# Замените путь на конкретный созданный .dump.
docker compose --env-file .env.postgres -f compose.postgres.yml exec -T db \
  sh -c 'export PGPASSWORD="$APP_DB_PASSWORD"; exec pg_restore -h 127.0.0.1 -U "$APP_DB_USER" -d balance_restore --no-owner --no-privileges --single-transaction --exit-on-error' \
  < backups/ИМЯ_РЕЗЕРВНОЙ_КОПИИ.dump
```

Это не переключает сайт и не меняет рабочую БД. Проверьте число записей,
версию `alembic_version` и вход в изолированном тестовом приложении перед
планированием восстановления рабочего сервиса.

## Важно перед настоящими данными клиники

Этот комплект хранит **контакты и заявки клиентов**, учётные записи сотрудников,
справочники и аудит. Пациентские аккаунты, медицинские карты, назначения и файлы
анализов пока не реализованы. PostgreSQL сам по себе их не добавляет.

Для реальных данных обязательны HTTPS перед сайтом, ограничение доступа к
`/admin`/документации (например VPN), обновления, защита диска и резервных копий,
контроль доступа и соблюдение применимых требований к персональным и медицинским
данным Кыргызстана. Ограничитель частоты запросов пока локальный на процесс;
этот Compose запускает один worker. SIEM и защищённое внешнее хранение аудита
в данный комплект не входят.
