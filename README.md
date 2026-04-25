# 🚀 Запуск барбершоп бота — покрокова інструкція

## Що потрібно отримати перед запуском

### 1. BOT_TOKEN
1. Відкрий @BotFather в Telegram
2. /newbot → дай ім'я → отримай токен
3. Скопіюй токен

### 2. ANTHROPIC_API_KEY
- Вже є у тебе на console.anthropic.com

### 3. OWNER_CHAT_ID (твій Telegram ID)
1. Напиши @userinfobot
2. Скопіюй твій ID (число)

### 4. Google Sheets (для збереження лідів)

**Крок 1: Створи таблицю**
- Відкрий sheets.google.com → нова таблиця
- Назви: "Sharp Co Leads"
- Скопіюй ID з URL: docs.google.com/spreadsheets/d/**ЦЕЙ_ID**/edit

**Крок 2: Service Account**
1. Відкрий console.cloud.google.com
2. Новий проект → назви "barbershop-bot"
3. APIs & Services → Enable APIs → ввімкни Google Sheets API
4. APIs & Services → Credentials → Create Credentials → Service Account
5. Дай ім'я → Create and Continue → Done
6. Клікни на створений Service Account → Keys → Add Key → JSON
7. Завантажиться файл credentials.json

**Крок 3: Дай доступ до таблиці**
- Відкрий credentials.json, знайди поле "client_email"
- Відкрий таблицю → Share → вставте цей email → Editor → Send

**Крок 4: Перетвори JSON в один рядок**
```bash
cat credentials.json | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)))"
```
Цей рядок і є значення GOOGLE_CREDENTIALS_JSON

---

## Деплой на Railway

```bash
# 1. Клонуй або завантаж файли проекту
# 2. Ініціалізуй git
git init
git add .
git commit -m "init barbershop bot"

# 3. Встанови Railway CLI
npm install -g @railway/cli

# 4. Логін
railway login

# 5. Новий проект
railway new

# 6. Деплой
railway up
```

**Встанови змінні в Railway Dashboard:**
- Відкрий твій проект на railway.app
- Variables → Add вручну кожну змінну з .env.example

---

## Тест бота

Після деплою напиши боту:
- "скільки коштує стрижка?" → має відповісти з ціною
- "хочу записатися" → має запитати ім'я
- "де ви знаходитесь?" → має дати адресу

Перевір що в таблиці з'явився рядок і тобі прийшло повідомлення в Telegram.

---

## Кастомізація під клієнта

Редагуй тільки SYSTEM_PROMPT в bot.py:
- Змінюй назву, адресу, телефон, Instagram
- Оновлюй прайс і майстрів
- Більше нічого чіпати не треба
