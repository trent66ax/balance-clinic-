#!/usr/bin/env bash
# Настройка ВМ клиники для Wazuh: маршрут до менеджера, пересборка клиники,
# установка агента и чтение логов. Запуск: sudo bash setup-vm-agent.sh [IP_WAZUH]
set -euo pipefail

MANAGER_IP="${1:-172.20.10.4}"
WAZUH_VERSION="4.14.5-1"
PROJECT_DIR="/opt/balance-prod"
AGENT_NAME="clinic-vm"
CONF="/var/ossec/etc/ossec.conf"

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
[ "$(id -u)" -eq 0 ] || { echo "Запусти через sudo"; exit 1; }

say "1/5 Маршрут до Wazuh ($MANAGER_IP) мимо Docker-сети 172.20.0.0/16"
# Docker на этой ВМ занял 172.20.0.0/16, поэтому без отдельного маршрута
# адрес ноутбука с Wazuh из хотспота (172.20.10.x) ищется внутри Docker.
GW="$(ip route show default | awk '/default/ {print $3; exit}')"
DEV="$(ip route show default | awk '/default/ {print $5; exit}')"
cat > /etc/default/wazuh-manager-route <<EOF
MANAGER_IP=$MANAGER_IP
GW=$GW
DEV=$DEV
EOF
cat > /etc/systemd/system/wazuh-manager-route.service <<'EOF'
[Unit]
Description=Route to Wazuh manager outside Docker networks
After=network-online.target docker.service
Wants=network-online.target
Before=wazuh-agent.service

[Service]
Type=oneshot
RemainAfterExit=yes
EnvironmentFile=/etc/default/wazuh-manager-route
ExecStart=/usr/sbin/ip route replace ${MANAGER_IP}/32 via ${GW} dev ${DEV}

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable wazuh-manager-route.service >/dev/null
systemctl restart wazuh-manager-route.service
ip route get "$MANAGER_IP" | head -1
for port in 1514 1515; do
  if timeout 5 bash -c "</dev/tcp/$MANAGER_IP/$port" 2>/dev/null; then
    echo "Порт $port на $MANAGER_IP доступен"
  else
    echo "ОШИБКА: порт $port на $MANAGER_IP недоступен (Wazuh запущен? брандмауэр Windows?)"; exit 1
  fi
done

say "2/5 Пересборка клиники с логами для SIEM (это может занять несколько минут)"
cd "$PROJECT_DIR"
# Сборка через сеть самой ВМ: из сети сборки Docker npm/pypi на этой ВМ недоступны.
for attempt in 1 2 3; do
  docker build --network host -t balance-clinic-backend:postgres ./backend \
    && docker build --network host -t balance-clinic-frontend:postgres \
         -f deploy/frontend.Dockerfile . \
    && break
  [ "$attempt" -lt 3 ] || { echo "ОШИБКА: сборка не удалась"; exit 1; }
  echo "Сборка не удалась, повтор через 10 с..."; sleep 10
done
docker compose --env-file .env.postgres -f compose.postgres.yml up -d
for i in $(seq 1 30); do
  [ -f /var/lib/docker/volumes/balance-postgres_clinic_nginx_logs/_data/access.log ] && break
  sleep 2
done
curl -s -o /dev/null -w "health: %{http_code}\n" http://127.0.0.1:3000/api/health || true

say "3/5 Установка агента Wazuh $WAZUH_VERSION"
if ! dpkg -s wazuh-agent >/dev/null 2>&1; then
  curl -fsSL https://packages.wazuh.com/key/GPG-KEY-WAZUH \
    | gpg --dearmor --yes -o /usr/share/keyrings/wazuh.gpg
  chmod 644 /usr/share/keyrings/wazuh.gpg
  echo "deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main" \
    > /etc/apt/sources.list.d/wazuh.list
  apt-get update -q
  WAZUH_MANAGER="$MANAGER_IP" WAZUH_AGENT_NAME="$AGENT_NAME" \
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q "wazuh-agent=$WAZUH_VERSION"
  apt-mark hold wazuh-agent >/dev/null
else
  echo "Агент уже установлен"
  sed -i "s#<address>[^<]*</address>#<address>$MANAGER_IP</address>#" "$CONF"
fi

say "4/5 Чтение логов клиники агентом"
if ! grep -q "balance-postgres_clinic_backend_logs" "$CONF"; then
  python3 - "$CONF" <<'PY'
import sys
path = sys.argv[1]
block = """
  <!-- Клиника «Баланс»: логи для SIEM -->
  <localfile>
    <log_format>json</log_format>
    <location>/var/lib/docker/volumes/balance-postgres_clinic_backend_logs/_data/backend.json</location>
  </localfile>
  <localfile>
    <log_format>syslog</log_format>
    <location>/var/lib/docker/volumes/balance-postgres_clinic_nginx_logs/_data/access.log</location>
  </localfile>
"""
text = open(path, encoding="utf-8").read()
i = text.rstrip().rfind("</ossec_config>")
open(path, "w", encoding="utf-8").write(text[:i] + block + text[i:])
PY
fi

say "5/5 Запуск агента"
systemctl daemon-reload
systemctl enable wazuh-agent >/dev/null
systemctl restart wazuh-agent
sleep 10
grep -E "Connected to the server|Analyzing file|ERROR" /var/ossec/logs/ossec.log | tail -n 8
echo
echo "ГОТОВО. Если IP ноутбука с Wazuh сменится: sudo bash $0 НОВЫЙ_IP"
