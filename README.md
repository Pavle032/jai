# AI Chat (Python + DeepSeek/YandexGPT)

Минимальный чат-интерфейс в стиле DeepSeek с серверным прокси к API.
Поддерживаются провайдеры: DeepSeek и YandexGPT.

## Запуск (Python)

1. Создайте `.env` на основе `.env.example`.
2. Вставьте ключи для нужного провайдера:
   - `DEEPSEEK_API_KEY` для DeepSeek
   - `YANDEX_API_KEY` и `YANDEX_MODEL_URI` для YandexGPT
3. (Опционально) задайте `DEFAULT_PROVIDER=deepseek` или `DEFAULT_PROVIDER=yandex`.
4. Запустите:

```bash
python3 app.py
```

Откройте `http://localhost:3000`.

## Что внутри

- `index.html` — разметка страницы
- `styles.css` — оформление интерфейса
- `script.js` — логика чата в браузере (устанавливать JS отдельно не нужно)
- `app.py` — Python API-прокси и статика

## Настройка YandexGPT

Пример `YANDEX_MODEL_URI`:

```bash
gpt://<folder_id>/yandexgpt-lite/latest
```

`folder_id` берется из вашего Yandex Cloud каталога.

## Почему так

Ключ API остается на сервере и не утекает в браузер.
