# Подключение клиники к Wazuh SIEM (участник 7)

## Как это устроено

```
 ВМ Ubuntu (docker compose клиники)                     Ноутбук с Wazuh (участник 7)
 ┌────────────────────────────────────────┐            ┌─────────────────────────────┐
 │ backend  → том clinic_backend_logs     │            │ wazuh.manager :1514 / :1515 │
 │            backend.json (JSON-события) │            │ правила 100100–100124       │
 │ frontend → том clinic_nginx_logs       │  агент     │ + встроенные web 31100+     │
 │ (nginx)    access.log (combined)       │ ─────────► │ dashboard https://localhost:8443
 │ wazuh-agent читает оба файла           │  1514/tcp  │                             │
 └────────────────────────────────────────┘            └─────────────────────────────┘
```

* `backend.json` — события по контракту SIEM (`app: "clinic"`, `event`, `client_ip`,
  `user_id`, `timestamp`). Пишет `backend/app/siem.py`. Без паролей, JWT и данных пациентов.
* `access.log` — запросы к сайту. По нему Wazuh сам ловит SQL-инъекции, XSS, сканеры.

| Событие (`event`)            | Когда                                   | Правило (уровень)                 |
|------------------------------|-----------------------------------------|-----------------------------------|
| `auth_failure`               | неверный email/пароль                   | 100101 (6), 5 раз → 100102 (10)   |
| `login_success`              | успешный вход                           | 100109 (3)                        |
| `rate_limit`                 | сработал лимит запросов (429)           | 100104 (7)                        |
| `access_denied`              | роль не та (403)                        | 100106 (5), 3 раза → 100115 (11)  |
| `auth_invalid_token`         | поддельный/просроченный JWT             | 100110 (6), 10 раз → 100111 (10)  |
| `auth_missing_token`         | закрытый API без токена                 | 100112 (3), 20 раз → 100113 (8)   |
| `auth_inactive_user`         | токен отключённого пользователя         | 100114 (7)                        |
| `user_created`               | создан пользователь                     | 100116 (8), админ → 100117 (12)   |
| `user_list` / `audit_view`   | просмотр пользователей / журнала аудита | 100118 (4) / 100119 (5)           |
| `appointment_created` и др.  | заявки                                  | 100120 (3)                        |
| `appointment_deleted`        | удаление заявки                         | 100121 (6), 5 раз → 100122 (10)   |
| `appointment_list`           | чтение списка заявок                    | 100123 (3), 20 раз/мин → 100124 (10) |

Правила проверены в `wazuh-logtest` версии 4.14.5.

## Шаг 1. Ноутбук с Wazuh

1. `clinic_rules.xml` из этой папки = файл правил SIEM (`siem/local_rules.xml` участника 7,
   монтируется в менеджер как `/var/ossec/etc/rules/clinic_rules.xml`).
2. В `siem/stack/docker-compose.yml` порты менеджера `1514:1514/tcp` и `1515:1515/tcp`
   (раньше были привязаны к старому IP `192.168.1.6`).
3. Запуск (из `siem/stack`):

   ```powershell
   docker compose -p clinic-p7-siem up -d
   ```

4. Открыть порты в брандмауэре Windows (PowerShell **от администратора**):

   ```powershell
   New-NetFirewallRule -DisplayName "Wazuh agents" -Direction Inbound -Protocol TCP -LocalPort 1514,1515 -Action Allow -Profile Private
   ```

   Сеть Wi-Fi/хотспота должна быть «Частной».
5. Узнать свой IP (`ipconfig` → IPv4 адаптера Wi-Fi), например `172.20.10.4`.

## Шаг 2. ВМ Ubuntu с клиникой

```bash
cd ~/balance-clinic            # папка проекта на ВМ
git pull                       # забрать изменения
docker compose --env-file .env.postgres -f compose.postgres.yml up -d --build
```

Проверить, что логи появились:

```bash
sudo tail -n 3 /var/lib/docker/volumes/balance-postgres_clinic_backend_logs/_data/backend.json
sudo tail -n 3 /var/lib/docker/volumes/balance-postgres_clinic_nginx_logs/_data/access.log
```

Проверить, что ВМ видит Wazuh (IP ноутбука с Wazuh):

```bash
nc -zv 172.20.10.4 1514 && nc -zv 172.20.10.4 1515
```

Установить агент **той же версии, что менеджер (4.14.5)**:

```bash
curl -s https://packages.wazuh.com/key/GPG-KEY-WAZUH | sudo gpg --no-default-keyring --keyring gnupg-ring:/usr/share/keyrings/wazuh.gpg --import
sudo chmod 644 /usr/share/keyrings/wazuh.gpg
echo "deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main" | sudo tee /etc/apt/sources.list.d/wazuh.list
sudo apt-get update
sudo WAZUH_MANAGER="172.20.10.4" WAZUH_AGENT_NAME="clinic-vm" apt-get install -y wazuh-agent=4.14.5-1
sudo apt-mark hold wazuh-agent
```

Добавить чтение логов: содержимое `agent-localfile.xml` вставить перед последней строкой
`</ossec_config>` в `/var/ossec/etc/ossec.conf`:

```bash
sudo nano /var/ossec/etc/ossec.conf
```

Запустить агент:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wazuh-agent
sudo tail -n 20 /var/ossec/logs/ossec.log      # ищем "Connected to the server"
```

Если IP ноутбука с Wazuh поменялся: исправить `<address>` в `/var/ossec/etc/ossec.conf`
и `sudo systemctl restart wazuh-agent`.

## Шаг 3. Демонстрация атак

С любого компьютера в сети (`IP_ВМ` — адрес сайта клиники, порт 3000):

```bash
# 1. Подбор пароля -> 100102
for i in $(seq 1 6); do curl -s -o /dev/null -X POST http://IP_ВМ:3000/api/auth/login \
  -H 'Content-Type: application/json' -d '{"email":"admin@balance.kg","password":"wrong"}'; done

# 2. Поддельный JWT -> 100111
for i in $(seq 1 10); do curl -s -o /dev/null http://IP_ВМ:3000/api/admin/users \
  -H 'Authorization: Bearer fake.token.here'; done

# 3. SQL-инъекция в URL -> встроенные правила 31103/31106
curl -s -o /dev/null "http://IP_ВМ:3000/api/doctors?id=1%27%20UNION%20SELECT%20password%20FROM%20users--"
```

В dashboard: Threat Hunting → фильтр `rule.groups:clinic` (свои правила) или
`agent.name:clinic-vm` (всё с ВМ).

## Важно знать

* В `deploy/nginx.conf` nginx теперь сам ставит `X-Forwarded-For`/`X-Real-IP` из адреса
  соединения. Раньше их можно было подделать заголовком и обойти лимит запросов или
  подставить чужой IP в SIEM. Если перед сайтом встанет внешний WAF/шлюз (участник 1),
  в nginx нужно доверять только его адресу (`set_real_ip_from`).
* Пути к томам указаны для обычного (rootful) Docker на Ubuntu и имени проекта
  `balance-postgres`. Проверить: `docker volume inspect balance-postgres_clinic_backend_logs`.
* `backend.json` ротируется приложением (10 МБ × 3 файла); `access.log` nginx не ротируется.
