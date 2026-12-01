# emprivod.ru

Каталог редукторов и мотор-редукторов. Сайт на Django, на сервере его отдаёт контейнер за nginx.

## Собственнику

После первого запуска источник правды — сервер, не этот репозиторий. Товары, тексты и фотографии правятся в админке: `https://emprivod.ru/admin/`.

Загруженная картинка попадает в `/srv/meuro/media`, запись о товаре — в файл `/srv/meuro/data/db.sqlite3`. Следующий деплой обновляет только код. Эти два каталога он не затирает.

Файл `db.sqlite3` и папка `media` в репозитории — снимок на момент переноса. Новые файлы, положенные в локальную `media` или закоммиченные в git, на сайт сами не приедут. Обратное тоже верно: правка на сервере не появляется в git.

Имеет смысл регулярно забирать копию с сервера. Это и есть бэкап:

```bash
sudo tar -C /srv/meuro -czf meuro-data-$(date +%F).tar.gz data media
```

Чтобы вернуть каталог, контейнер останавливают, каталоги `data` и `media` подменяют этой копией и запускают контейнер снова.

Пока сайт открыт только по HTTP, браузер не сохраняет сессию: cookies помечены как Secure. Формы и вход в админку заработают после сертификата:

```bash
sudo certbot --nginx -d emprivod.ru
```

Пароль приложения Gmail, который раньше лежал в `bep/settings.py`, лучше отозвать и выпустить новый. В репозитории его больше нет, но в истории git он остаётся.

## Деплой

Пуш в `main` запускает GitHub Actions.

1. Задача `build` на машине GitHub собирает образ из `Dockerfile` и кладёт его в GitHub Container Registry: `ghcr.io/tserashchuk/meuro:<sha коммита>` и тег `latest`. В образ не входят база, `media` и `.git`.
2. Задача `deploy` заходит на сервер по SSH пользователем `deploy` и выполняет `docker login`, `docker compose pull` и `docker compose up -d`. Токен для реестра Actions выдаёт сам, отдельный пароль GitHub на сервере не хранится.

Контейнер слушает только `127.0.0.1:8000`. Снаружи его открывает nginx на хосте: `/static/` берётся из `/srv/meuro/static`, `/media/` из `/srv/meuro/media`, остальные запросы уходят в gunicorn. При каждом старте контейнер прогоняет миграции и заново собирает статику.

На диске сервера:

```text
/srv/meuro/compose.yaml
/srv/meuro/.env
/srv/meuro/data/db.sqlite3
/srv/meuro/media/
/srv/meuro/static/
```

Секреты репозитория (Settings → Secrets and variables → Actions → Secrets):

| Имя | Назначение |
|---|---|
| `SSH_HOST` | адрес сервера |
| `SSH_PORT` | SSH-порт |
| `SSH_USER` | `deploy` |
| `SSH_KEY` | приватный ключ пользователя `deploy` |
| `SECRET_KEY` | ключ Django |
| `EMAIL_HOST_USER` | ящик, с которого уходят заявки |
| `EMAIL_HOST_PASSWORD` | пароль приложения Gmail |

Переменные (вкладка Variables, не Secrets):

| Имя | Пример |
|---|---|
| `ALLOWED_HOSTS` | `emprivod.ru,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | `https://emprivod.ru` |

`127.0.0.1` в `ALLOWED_HOSTS` нужен проверке живости контейнера. Локальный `runserver` эти переменные не читает.

Пользователь `deploy` без пароля, в группе `docker`. Каталоги `/srv/meuro` принадлежат ему. Nginx и сертификат живут на хосте и в деплой не входят.
