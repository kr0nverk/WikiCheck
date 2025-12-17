### Пример **проекта на Python**, который:

* проверяет страницу https://en.wikipedia.org/wiki/Deaths_in_August_2023;
* находит новые пункты (новые строки);
* для каждого нового пункта:
  * сохраняет имя человека и ссылку на новость о смертью (для поиска используется апи википедии).
  * состояние уже обработанных пунктов хранится в seen_deaths_items.json.
  * отправляет по почте письмо, в письмо вставляет первый абзац статьи (чистый текст, без ссылок/сносок/“спецсимволов”, убирает ударения).

Структура проекта:

```02_test_task
WikiCheck/
 ├─ main.py
 ├─ seen_deaths_items.json
 └─ README.md
```

### Как запустить

Установить параметры (пример Gmail)
```
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "your@gmail.com")
SMTP_PASS = os.getenv("SMTP_PASS", "yourpass")
MAIL_TO   = os.getenv("MAIL_TO", "target@example.com")
```
#### ВАЖНО (для Gmail)

Обычный пароль НЕ будет работать. Нужно создать `App Password`

### Запуск
```
python3 main.py
```

#### Что можно быстро настроить

* Частоту проверки: `CHECK_EVERY_SECONDS`
* Адрес страницы (если нужен другой месяц/год): `PAGE_TITLE`
* Уже загруженные данные хранятся в: `STATE_FILE`

#### PS.
Для быстрой проверки появления новых людей в списке, можно удалить строку в файле `seen_deaths_items.json`