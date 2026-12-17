# Деплой на AWS (один EC2 + docker compose)

Что получится: `http://<ЭЛАСТИК-IP>` — сайт, `http://<IP>/api/v1/readyz` — проверка API.
Внутри одной машины: nginx → Next.js + FastAPI, PostgreSQL, Redis, S3-хранилище (rustfs). Голос — mock, Telegram — mock.
Стоимость ≈ $15–20/мес (t3.small) — на $100 кредитов хватит на месяцы.

## 1. Создать EC2 (AWS Console)
1. Регион — любой ближний (например `eu-central-1`).
2. EC2 → **Launch instance**:
   - AMI: **Ubuntu 24.04** (или Amazon Linux 2023)
   - Type: **t3.small** (2 ГБ; на t3.micro сборка Next.js может не влезть)
   - Key pair: создать и скачать `.pem`
   - Storage: **20 GiB** gp3
   - Security group, входящие правила: **22** (SSH, лучше My IP), **80** (Anywhere), **9000** (Anywhere — отсюда браузер грузит вложения)
3. EC2 → **Elastic IPs → Allocate** → **Associate** с инстансом (иначе IP меняется при перезапуске).

## 2. Запустить установку
Подключись: кнопка **Connect → EC2 Instance Connect** в консоли (или `ssh -i key.pem ubuntu@<IP>`; на Amazon Linux пользователь `ec2-user`). Затем:

```bash
git clone https://github.com/AslanMurzalin/WebFrontFinal_ARSK.git app
cd app
bash deploy/aws/bootstrap.sh <ЭЛАСТИК-IP>
```

Скрипт ставит Docker, добавляет swap, генерирует секреты в `deploy/aws/.env`, собирает образы (5–10 минут), прогоняет миграции и поднимает всё.

> Важно: скрипт должен быть в ветке, которую клонируешь. Файлы `deploy/aws/*` нужно закоммитить в репозиторий (или скопировать на сервер вручную).

## 3. Проверка
```bash
curl http://<IP>/api/v1/readyz     # {"status":"ok"}
docker compose -f deploy/aws/docker-compose.prod.yml ps
docker compose -f deploy/aws/docker-compose.prod.yml logs -f backend
```
Открой `http://<IP>` в браузере, зарегистрируйся, создай сервер/канал, отправь сообщение (проверяет WebSocket) и загрузи файл (проверяет S3 на порту 9000).

## 4. Обновление после новых коммитов тиммейтов
```bash
cd ~/app && bash deploy/aws/update.sh
```
(Фронтенд собирается заново с вшитым адресом, поэтому нужен `--build` — скрипт это делает.)

## Ограничения (честно для защиты)
- Только HTTP: домена нет, значит нет HTTPS. Из-за этого **голосовой канал (LiveKit/WebRTC) не включён** — браузеры требуют HTTPS для микрофона. Для голоса нужны домен + сертификат (Caddy/Let's Encrypt или ALB + ACM) и открытые UDP-порты.
- Один сервер, без отказоустойчивости. В репозитории есть `infra/terraform` + `infra/k8s` под EKS — это «целевая» архитектура, она дороже (~$150+/мес) и не доведена до рабочего состояния, поэтому тут не используется.
- Порт 9000 открыт всем (presigned URL защищены подписью). Резервных копий нет: делай снапшот EBS-диска перед защитой.
- Секреты лежат в `deploy/aws/.env` на сервере (права 600, в git не попадает).

## Если что-то сломалось
- `bootstrap.sh` упал на сборке с «Killed» — не хватило памяти: проверь swap (`free -h`) или возьми t3.medium.
- Сайт открывается, но API-запросы падают — в `.env` неверный `PUBLIC_HOST` (должен быть Elastic IP). Поправь `PUBLIC_HOST`, `CORS_ORIGINS`, `S3_ENDPOINT_URL` и снова `bash deploy/aws/update.sh`.
- Бэкенд перезапускается — `docker compose ... logs backend` (в `APP_ENV=prod` секреты проверяются: все ≥ 32 символов, скрипт их генерирует сам).
- Когда закончишь — **Terminate instance** и **Release Elastic IP**, чтобы не тратить кредиты.
