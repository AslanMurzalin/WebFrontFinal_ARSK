# Деплой на AWS (EKS) — пошагово

Результат: `https://app.qazcord.site` (сайт), `https://api.qazcord.site` (API), `https://dev.qazcord.site` (dev), HTTPS от Let's Encrypt.
Всё создаётся Terraform'ом, деплой идёт из GitHub Actions без постоянных ключей AWS (OIDC).

**Стоимость:** около $7 в сутки (EKS ~$73/мес, NAT ~$33, 2 ноды t3.medium ~$60, RDS ~$13, Redis ~$12, балансировщик ~$17). На $100 хватит примерно на 2 недели. После защиты — шаг 10 «Удалить всё».

## 0. Предварительно
- Файлы из этого пакета закоммичены и запушены в `main` (через Кодекса, см. промпт в чате).
- Для каждого изменения создай GitHub Issue с лейблом `infra` (иначе по правилам курса не засчитают). Минимум такие:
  1. `infra`: Terraform — сети, EKS, RDS, Redis, ECR, секреты
  2. `infra`: Kubernetes ingress, cert-manager и домен qazcord.site
  3. `infra`: CI/CD деплой в EKS через GitHub OIDC
  4. `infra`: Terraform plan на pull request
  В описании коммита/PR пиши `Closes #номер`.

## 1. Открыть AWS CloudShell
В AWS Console вверху справа выбери регион **Europe (Frankfurt) eu-central-1**, затем нажми значок **`>_`** (CloudShell) в верхней панели. Подожди, пока откроется терминал.

## 2. Скачать код и поставить инструменты
```bash
git clone https://github.com/AslanMurzalin/WebFrontFinal_ARSK.git app
cd app
bash infra/scripts/01-install-tools.sh
source ~/.bashrc
```

## 3. Создать хранилище состояния Terraform
```bash
bash infra/scripts/02-bootstrap-state.sh
```
Скрипт в конце напечатает две команды (`terraform init ...` и `terraform apply ...`). Скопируй и выполни их по очереди. В `apply` замени `ТВОЙ_EMAIL` на свою почту (на неё придут предупреждения о расходах). Перед `terraform init` перейди в папку: `cd infra/terraform`.

Напиши `yes`, когда Terraform спросит подтверждение. Создание занимает **15–25 минут** (EKS медленный). Держи вкладку открытой и иногда нажимай клавишу, чтобы CloudShell не уснул. Если сессия оборвалась, открой CloudShell снова, `cd app/infra/terraform` и повтори `terraform init ...` и `terraform apply ...`: Terraform продолжит с того же места.

## 4. Привязать домен
```bash
terraform output route53_name_servers
```
Получишь 4 адреса вида `ns-123.awsdns-45.org`. В Namecheap: **Domain List → Manage** у `qazcord.site` → раздел **Nameservers** → выбери **Custom DNS** → вставь 4 адреса (без точки в конце) → нажми зелёную галочку.
Обновление DNS занимает от 5 минут до часа.

## 5. Поставить компоненты в кластер
```bash
cd ~/app
bash infra/scripts/03-bootstrap-cluster.sh ТВОЯ_ПОЧТА@gmail.com
```
Скрипт ставит ingress-nginx, cert-manager, metrics-server, создаёт DNS-записи и в конце печатает 5 значений для GitHub.

## 6. Добавить переменные в GitHub
Репозиторий → **Settings → Secrets and variables → Actions → Variables → New repository variable**. Добавь шесть переменных (значения напечатал скрипт из шага 5):

| Имя | Значение |
|---|---|
| `AWS_DEPLOY_ROLE_ARN` | из вывода скрипта |
| `AWS_REGION` | `eu-central-1` |
| `EKS_CLUSTER_NAME` | `qazcord-prod-eks` |
| `DOMAIN` | `qazcord.site` |
| `APP_SECRET_NAME` | `qazcord-prod/app` |
| `TF_STATE_BUCKET` | `qazcord-tfstate-<ID твоего аккаунта>` (напечатан на шаге 3) |

## 7. Задеплоить
GitHub → вкладка **Actions** → **Deploy to EKS** → **Run workflow** → environment `prod` → **Run workflow**.
Сборка и выкатка занимают 10–15 минут. В конце workflow сам проверит `https://api.qazcord.site/api/v1/readyz`.
Открой `https://app.qazcord.site`. Сертификат может появиться через 1–3 минуты после первого деплоя.

Dev-окружение: тот же workflow, но environment `dev` (адрес `https://dev.qazcord.site`).
Дальше деплой идёт сам при каждом push в `main`.

## 8. Если что-то не так
В CloudShell:
```bash
aws eks update-kubeconfig --region eu-central-1 --name qazcord-prod-eks
kubectl -n qazcord-prod get pods
kubectl -n qazcord-prod logs deploy/qazcord-backend --tail=50
kubectl -n qazcord-prod get certificate
kubectl -n qazcord-prod describe ingress qazcord-ingress
```
Пришли вывод, разберёмся.

## 9. LiveKit Cloud и Telegram-оповещения

Terraform создаёт пустой секрет `qazcord-prod/integrations` (для dev — `qazcord-dev/integrations`). Перед ручным запуском Deploy to EKS открой его в AWS Secrets Manager в регионе `ap-southeast-2`, выбери **Retrieve secret value → Edit**, вставь JSON со своими значениями и сохрани:

```json
{
  "livekit_url": "wss://YOUR_PROJECT.livekit.cloud",
  "livekit_api_key": "YOUR_LIVEKIT_API_KEY",
  "livekit_api_secret": "YOUR_LIVEKIT_API_SECRET",
  "telegram_bot_token": "YOUR_BOTFATHER_TOKEN",
  "telegram_chat_id": "YOUR_TELEGRAM_CHAT_ID"
}
```

Не добавляй эти значения в GitHub, Terraform variables, issues или логи. После обновления секрета вручную запусти **Actions → Deploy to EKS → Run workflow → prod**. Деплой прокинет LiveKit Cloud credentials в backend, а Grafana будет отправлять настроенные alert rules в Telegram. Telegram webhook для Phone-to-Dev остаётся mock и не включается этой настройкой.

Проверка: в Telegram нажми Start у бота; затем в Grafana проверь, что contact point `QazCord Telegram` и notification policy загружены. Уведомление придёт при срабатывании существующих alert rules (например, высокий error rate или недоступность сервиса).

## 10. Что сознательно не доделано (честно для защиты)
- PgBouncer задеплоен, но приложение подключается к RDS напрямую: asyncpg через PgBouncer в transaction-режиме нужно отдельно настроить и протестировать (нагрузочный тест).
- OpenTelemetry-коллектор, дашборды, WAF и AI On-Call не входят в этот пакет.
- Секреты хранятся в AWS Secrets Manager, но в кластер попадают как обычные Kubernetes Secrets (создаются CI при деплое). External Secrets Operator не ставили.
- Скриншот SSL Labs (`docs/infra/tls-proof.png`) надо сделать руками на ssllabs.com для `api.qazcord.site`.

## 11. Удалить всё после защиты
```bash
cd ~/app
helm uninstall ingress-nginx -n ingress-nginx   # удаляет балансировщик, иначе destroy зависнет
cd infra/terraform
terraform destroy -var="aws_region=eu-central-1"
```
Бакет состояния `qazcord-tfstate-*` и таблицу `qazcord-tflock` удали руками в консоли (S3 и DynamoDB).
