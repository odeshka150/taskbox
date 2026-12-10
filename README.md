# TaskBox — менеджер личных задач

Учебное REST API: FastAPI, Pydantic, SQLAlchemy ORM, SQLite и Argon2id.
Python 3.11+. Папки `app/users`, `app/auth` и `app/tasks` содержат
схемы, модели, сервисы и маршруты. При запуске создаётся `taskbox.db`.

## Запуск (Windows PowerShell)

Распакуйте архив, откройте папку `task-manager-api` в VS Code и выберите
**Терминал → Создать терминал**. Далее по порядку:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

macOS/Linux: замените `py` на `python3`, а путь к Python окружения на
`.venv/bin/python`. В браузере откройте http://127.0.0.1:8000/docs.
`GET /api/health` возвращает `{"status":"ok"}`. OpenAPI: `/openapi.json`.

## Маршруты

| Метод | Путь | Результат |
|---|---|---|
| GET | /api/health | 200: доступность |
| POST | /api/users/register | 201: профиль |
| POST | /api/auth/login | 200: токен, Cookie |
| POST | /api/auth/logout | 204: выход |
| GET | /api/users/me | 200: профиль |
| PATCH | /api/users/me | 200: изменённый профиль |
| POST | /api/tasks | 201: задача |
| GET | /api/tasks | 200: items, total, limit, offset |
| GET | /api/tasks/{task_id} | 200: задача |
| PATCH | /api/tasks/{task_id} | 200: изменённая задача |
| DELETE | /api/tasks/{task_id} | 204: удалено |

Авторизация: зарегистрируйте двух тестовых пользователей со своими
выдуманными паролями. В Swagger используйте **Try it out → Execute**.
После входа текущий браузер автоматически отправляет Cookie. Для Bearer
откройте **Authorize → BearerAuth** и вставьте значение `access_token`
без префикса Bearer. Для чистого Bearer в Swagger примените его в отдельном
профиле браузера; для чистого Cookie снимите Bearer через **Authorize**.
Заголовок имеет приоритет, неверный Bearer не подменяется Cookie.
Каждый вход действует 24 часа, выход отзывает только выбранную сессию.
В базе хранятся хеши, а не пароли или исходные токены.

Задача: обязательное `title`; `description` и `due_date` допускают null.
Статусы: pending, in_progress, completed. Приоритеты: low, medium, high.
Список: статус, приоритет, поиск по заголовку, limit (1–100), offset (от 0).
Чужие и отсутствующие задачи дают один ответ 404. Порядок: от нового id к старому.

## Тестирование и защита

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest -v
```

Тесты используют временную БД. Для защиты: health → регистрация двух
пользователей → вход → профиль по Cookie и Bearer → создать несколько задач →
поиск, фильтрация, limit/offset → PATCH → чужие GET/PATCH/DELETE (404) →
удаление (204) → выход из одной из двух сессий (другая работает).
Остановить сервер можно через Ctrl+C. Повторный запуск сохраняет данные.
При необходимости `TASKBOX_DB` задаёт путь к отдельному файлу SQLite.

Учебный проект для localhost. Для открытого интернета требуются HTTPS,
полноценная CSRF-защита, защита от перебора и эксплуатационная настройка.
Не отправляйте БД, токены, пароли и папку .venv.
