# gradius — модуль-клиент Gradius API

Неофициальный Python-клиент для **Gradius API v1** ([документация](https://docs.gradius.pro)) — API для монетизации AI-продуктов нативной markdown-рекламой. Живёт в проекте Leyla отдельным пакетом `gradius/` и не зависит от кода бота: импортируется как `from gradius import AsyncGradius`.

- синхронный `Gradius` и асинхронный `AsyncGradius` клиенты на `httpx`;
- методы сгруппированы по разделам API: `client.dialogue`, `client.generation`, `client.utility`, `client.thinking`;
- типизированные модели ответов (dataclass'ы) с доступом к исходному JSON через `.raw`;
- иерархия исключений для HTTP- и сетевых ошибок; no-ad — **не** исключение;
- ключ API из аргумента или переменной окружения, настраиваемые таймауты и повторы при сетевых сбоях;
- хелперы `insert_native_ad()` и `sanitize_headers()`.

## Что покрывает библиотека

В документации Gradius описано ровно четыре эндпоинта, все — `POST` с JSON:

| Раздел клиента | Эндпоинт | Для чего | Ответ |
|---|---|---|---|
| `client.dialogue` | `/v1/native/dialogue_model/chat` | нативная вставка внутрь ответа чат-модели | массив вставок (`[]` = нет рекламы) |
| `client.generation` | `/v1/native/generation_model/chat` | баннер рядом с результатом генерации (картинка, аудио, файл…) | объект с `have_ads` |
| `client.utility` | `/v1/native/utility_service/chat` | баннер в utility-сервисах и ботах (Discord, Telegram-группы…) | объект с `have_ads` |
| `client.thinking` | `/v1/thinking/dialogue_model/chat` | баннер на время thinking-режима модели | объект с `have_ads` |

Базовый URL: `https://api.adlean.pro`, авторизация — заголовок `Auth: <PUBLISHER_API_KEY>`.

> ### Чего нет в документации (и поэтому нет в библиотеке)
>
> - **Провижининга, метрик/статистики, управления кампаниями или ключами** — в публичной документации таких эндпоинтов нет. Цены показа/клика приходят только в ответах рекламных эндпоинтов (`show_price` / `click_price`, `price.*`). Настройки правил показа делаются в личном кабинете паблишера, а не через API.
> - **Стриминга** — API отвечает обычным JSON. Документация лишь советует при стриминге ответа модели отправлять в `dialogue` готовый ответ один раз, а не на каждый токен.
> - **Лимитов запросов** — в документации не указаны. На случай 429 есть `RateLimitError`.
> - **Формата тела ошибок** — описан только `401 Unauthorized`. Библиотека пытается взять `detail` / `message` / `error` из JSON, иначе берёт текст ответа.
> - Legacy-эндпоинт `/engine/send_message` отключён 1 июля 2026 и не поддерживается.
> - Баннеры для сайтов (`banner@gradius.pro/<key>`) приходят через тот же `dialogue` и рендерятся скриптом `bns.js` на фронтенде; ручного вызова `/banners/{key}` документация не требует, поэтому его здесь нет.
>
> Нестыковка в документации: в разделе про ошибки в `llms.txt` сказано, что no-ad — это `[]` для **всех** эндпоинтов, а в описаниях generation/utility/thinking — объект с `have_ads: false`. Библиотека понимает оба варианта и в обоих случаях возвращает `AdResponse(have_ads=False)`.

Если нужен эндпоинт, которого нет в клиенте, используйте низкоуровневый `client.request(path, params=..., json=...)`.

## Установка

Отдельно устанавливать не нужно — пакет лежит в корне проекта. Единственная зависимость, `httpx`, добавлена в `requirements.txt`:

```powershell
pip install -r requirements.txt
```

Для тестов дополнительно нужен pytest (на Python 3.10.0 pytest 9 падает с внутренней ошибкой, поэтому `<9`):

```powershell
pip install "pytest>=7,<9"
```

## Настройка

```python
from gradius import Gradius, AsyncGradius

client = Gradius(api_key="...")      # или переменная окружения GRADIUS_API_KEY
client = Gradius(
    timeout=5.0,                     # секунды или httpx.Timeout(...); по умолчанию 10
    max_retries=2,                   # повторы только при сетевых ошибках/таймаутах; по умолчанию 0
    base_url="https://api.adlean.pro",  # или GRADIUS_BASE_URL
    default_headers={"X-Request-Source": "my-bot"},
)
```

- Ключ храните **только на сервере**: не кладите его во фронтенд, мобильное приложение, логи. Это прямое требование Gradius — при утечке по вине площадки возможны штрафы.
- Создайте **один клиент** на приложение и переиспользуйте его (внутри — пул соединений httpx). Закрывайте через `close()` / `await aclose()` или контекстный менеджер.
- `chat_id` и `user_id` обязательны для всех вызовов: `chat_id` стабилен в рамках диалога/сессии, `user_id` — стабилен и непуст. Пустые значения отклоняются ещё до запроса (`ValueError`).
- Каждый метод принимает `timeout=` для переопределения таймаута на один вызов.
- Можно передать свой `http_client=httpx.Client(...)` / `httpx.AsyncClient(...)` (прокси, свой транспорт). Такой клиент библиотека не закрывает.

## Использование по разделам

### Dialogue — нативная реклама в ответе чат-модели

На каждую пару сообщений — два вызова: вопрос пользователя (`role=user`, сохраняет контекст) и готовый ответ модели (`role=assistant`, только он может вернуть рекламу).

```python
import asyncio
from gradius import AsyncGradius

async def main():
    async with AsyncGradius() as gradius:
        await gradius.dialogue.user_message(
            chat_id="chat_8f8f7d21", user_id="user_42",
            text="Как выбрать CRM?", user_metadata={"platform": "web"},
        )

        answer = "Для старта подойдет CRM с простой аналитикой."   # ответ вашей модели
        ads = await gradius.dialogue.assistant_message(
            chat_id="chat_8f8f7d21", user_id="user_42",
            text=answer, model_version="gpt-4.1-mini", lang="ru",
        )

        final_answer = ads.apply_to(answer)   # вставит native-text-ad по insert_index или вернёт ответ как есть
        print(final_answer)

        if (ad := ads.native_text_ad()) is not None:
            print(ad.content.insert_index, ad.show_price, ad.click_price)

asyncio.run(main())
```

Универсальный метод — `dialogue.send(chat_id=..., user_id=..., role="user" | "assistant", text=..., lang="ru", model_version=None, user_metadata=None)`.

`DialogueResponse` ведёт себя как список `Placement` (`len`, итерация, индексы; `bool(ads)` — есть ли вставки). Полезное:

- `ads.native_text_ad()` — первая вставка `native-text-ad` или `None`;
- `ads.apply_to(answer)` — вставка рекламы в текст (то же, что `insert_native_ad`);
- `ads.web_banners()` — вставки `type="banner"` с `content.format="web"` (для сайтов);
- `ads.raw` — исходный JSON.

#### Баннеры на сайте

Баннеры приходят из того же `dialogue`. Документация требует передавать в `user_metadata.headers` заголовки **входящего запроса браузера** (без cookie, токенов и прочих секретов) в обоих вызовах — `role=user` и `role=assistant`:

```python
from gradius import sanitize_headers

meta = {"headers": sanitize_headers(request.headers)}   # request — входящий запрос вашего веб-фреймворка
await gradius.dialogue.user_message(chat_id=chat_id, user_id=user_id, text=question, user_metadata=meta)
ads = await gradius.dialogue.assistant_message(chat_id=chat_id, user_id=user_id, text=answer, user_metadata=meta)

for banner in ads.web_banners():
    marker = banner.content.content   # строка целиком, включая banner@gradius.pro/<key>
    # отдайте её фронтенду: он вставит её через textContent под ответ; bns.js отрисует баннер
```

Тестовый баннер (после согласования доступа с Gradius): отправьте вопрос с `role=user`, затем `text="&&&banner&&&"` с `role=assistant`.

### Generation — баннер к результату генерации

```python
from gradius import Gradius

with Gradius() as gradius:
    ad = gradius.generation.get_ad(
        chat_id="image_session_77", user_id="user_42",
        text="Сгенерируй обложку для подкаста про запуск малого бизнеса.",
        model_version="image-v3",
        user_metadata={"surface": "result_caption"},
    )
    if ad:                      # то же, что ad.have_ads
        print(ad.content)       # готовый markdown, ссылка уже внутри — не переписывайте её
        print(ad.cta_text, ad.cta_link)            # например, для кнопки в Telegram
        print(ad.price.show_price, ad.price.click_price)
        print(ad.ad_context.campaign_id, ad.ad_context.similarity)
```

`role` этому эндпоинту не передаётся.

### Utility — баннер в utility-сервисах и ботах

Оба текста необязательны: можно передать оба, один или ни одного. `model_version` и `lang` этот эндпоинт не принимает — в методе их нет.

```python
ad = await gradius.utility.get_ad(
    chat_id=str(channel.id), user_id=str(author.id),
    user_text_request="Найди и скачай спокойный трек для travel-видео",
    model_text_answer="Нашел несколько треков без вокала",
    user_metadata={"tool": "music_downloader"},
)
if ad.have_ads:
    await channel.send(ad.content)     # показывайте после полезного ответа сервиса

# групповой helper-бот без текстов
ad = await gradius.utility.get_ad(chat_id="guild_1", user_id="user_42",
                                  user_metadata={"tool": "group_helper_bot"})
```

### Thinking — реклама в thinking-режиме

Работает только как дополнение к уже подключённому `dialogue`. Вопрос пользователя отправляется сюда (а не в `dialogue.user_message`), пока модель «думает»; баннер должен остаться и после готового ответа.

```python
ad = await gradius.thinking.get_ad(
    chat_id="chat_8f8f7d21", user_id="user_42",
    text="А какие CRM подойдут для небольшого отдела продаж?",
    model_version="gpt-4.1-mini",
)   # role по умолчанию "user"; role="assistant" — штатный no-ad
if ad:
    show_banner(ad.content, ad.cta_text, ad.cta_link)
```

### Низкоуровневый вызов

```python
data = client.request("/v1/native/utility_service/chat",
                      params={"chat_id": "c", "user_id": "u"},
                      json={"user_metadata": {}})   # вернёт «сырой» JSON
```

## Обработка ошибок

```
GradiusError
├── GradiusConfigError        нет API-ключа и т.п.
├── APIConnectionError        сеть/DNS/TLS
│   └── APITimeoutError       таймаут
├── InvalidResponseError      не-JSON или неожиданная структура
└── APIStatusError            HTTP >= 400  (.status_code, .body, .response)
    ├── AuthenticationError   401 — ключ отсутствует или не найден
    ├── BadRequestError       прочие 4xx (контракт query/body)
    │   ├── PermissionDeniedError     403
    │   ├── NotFoundError             404
    │   ├── UnprocessableEntityError  422
    │   └── RateLimitError            429
    └── ServerError           5xx
```

Неверные аргументы (пустой `chat_id`/`user_id`, `role` не `user`/`assistant`, `lang` не из двух букв) дают `ValueError` до отправки запроса.

Gradius рекомендует не блокировать основной ответ продукта из-за рекламы:

```python
from gradius import GradiusError, AuthenticationError

try:
    ad = await gradius.utility.get_ad(chat_id=chat_id, user_id=user_id, model_text_answer=result)
except AuthenticationError:
    log.error("Gradius: неверный API-ключ")   # ошибка конфигурации — стоит чинить
    ad = None
except GradiusError as exc:
    log.warning("Gradius недоступен: %s", exc)  # продолжаем без рекламы
    ad = None
```

Повторы (`max_retries`) делаются только при сетевых ошибках и таймаутах, с экспоненциальной паузой 0.5 → 1 → 2 … с. HTTP-ошибки и no-ad не повторяются (no-ad повторять нельзя по правилам Gradius).

## Правила показа (кратко из документации)

- no-ad — нормальный ответ: не показывайте заглушки, не ретрайте.
- Не переписывайте и не удаляйте ссылки в `content`, не собирайте CTA-ссылку вручную.
- Реклама не должна исчезать после перезагрузки, смены чата или со временем; проверьте читаемость в светлой и тёмной темах.
- В `dialogue` вставляйте рекламу только по `insert_index`; в остальных эндпоинтах — отдельным markdown-блоком.

## Тесты

Тесты работают на мок-ответах (`httpx.MockTransport`), реальный ключ и сеть не нужны:

Из корня проекта:

```powershell
python -m pytest tests/gradius -q
```

## Структура

```
gradius/
  README.md    этот файл
  client.py    Gradius / AsyncGradius и разделы dialogue, generation, utility, thinking
  _base.py     конфиг, сборка запросов, разбор ответов (общие для sync/async)
  models.py    DialogueResponse, Placement, PlacementContent, AdResponse, AdContext, Price
  errors.py    иерархия исключений
  helpers.py   insert_native_ad, sanitize_headers
tests/gradius/ pytest на мок-HTTP
```
