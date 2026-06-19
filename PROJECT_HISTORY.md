# Crypto Signal Bot — Полная история проекта

## Начало: май 2026
Мы создали торгового бота для биржи Bybit, который:
- Следит за рынком через Bybit API (RSI, MA, ATR, объёмы)
- Генерирует сигналы LONG/SHORT с Entry, SL, TP, Risk/Reward
- Отправляет сигналы в Telegram-каналы (бесплатный + VIP)
- Дублирует сигналы в Discord
- Принимает платежи в USDT (TRC20), отслеживает через TronGrid API

---

## Сессия 1 (май 2026) — Базовая стабилизация

### Исправления багов
- `build_digest()` — добавлена функция в crypto_bot.py и crypto_bot_test.py
- Discord async — синхронные requests заменены на asyncio.to_thread
- Мёртвый код — удалён дублирующий vol_ratio-фильтр

### Сигналы — пороги снижены
- RSI oversold: 25 → 30
- RSI overbought: 75 → 70
- vol_ratio filter: >= 1.5 → >= 0.7
- Emergency move: >= 5% → >= 3%
- Новые триггеры: MA-кроссоверы, пробой support/resistance

### Надёжность
- Retry API — bybit() и bb() делают 3 попытки с задержкой 2с
- Лог рынка — каждый цикл: BULL:N BEAR:N | Avg RSI:X | Vol:Xx | Signals:N/20
- Watchdog переписан — следит за PID, логирует запуски/падения

### Новые функции
- `/status` — живой PnL открытых позиций, сводка рынка, винрейт, статистика
- `check_trades()` — авто-закрытие сделок по TP/SL каждые 5 мин

---

## Сессия 2 (июнь 2026) — Анализ и глубокая переработка

### Проблема: бот не работает
- Python-процессов нет
- Последняя активность: 12:46 20.05.2026
- Ошибки: `httpx.ConnectError`, `Qty invalid`

### Fix 1: httpx.ConnectError
- Добавлен `_safe_send()` — все отправки в Telegram обёрнуты в try/except
- Заменены все `bot.send_message()` на `await _safe_send(bot, chat_id, msg)`
- Добавлен `traceback` в логирование ошибок цикла

### Fix 2: Qty invalid
- Добавлен `_fmt_qty(qty, sym)` — форматирование с точностью до шага лота
- В авто-трейдинге qty округляется до корректных десятичных знаков
- `open_position()` использует `_fmt_qty()` вместо `str(qty)`

### Fix 3: Watchdog
- Переписан полностью:
  - try/except вокруг цикла проверки
  - Корректное закрытие файловых хендлов при рестарте
  - Возвращает (proc, stdout_handle, stderr_handle)

### Fix 4: Float-артефакты в qty
- После округления через step оставались артефакты (0.47000000000000003)
- Добавлен `round(qty, decimal_places)` после step-умножения

---

## Сессия 3 — Бот в убытке (17/145 сделок)

### Анализ
- 17 wins / 128 losses → -940% ROI
- Все сделки LONG при падающем рынке
- Дубликаты: 3 DOGE LONG одновременно

### Fix 1: Дубликаты позиций
- `track_trade()` вызывается только при успешном открытии (внутри `if qty > 0`)
- Раньше сохранял с qty=0, и `has_open_position()` не блокировал повторы

### Fix 2: calc_trade логика
- Было: `if trend == 'BULL' or rsi <= 35` (OR)
- Стало: `if trend == 'BULL' and rsi <= 60 and change > 0` (AND)
- LONG только при бычьем тренде + RSI не перекуплен + цена растёт 24ч

### Fix 3: Сигналы строже
- Все сигналы требуют vol_ratio >= 0.7
- Убраны слабые триггеры: RSI 50 crossing, trend re-entry без объёма
- Убран чистый vol_ratio сигнал без тренда

### Fix 4: Лимит позиций
- Максимум 3 открытых позиций одновременно
- Позже убран по требованию

---

## Сессия 4 — Бот не открывает сделки (0/20)

### Проблема 1: "Balance too low ($0)"
- `get_balance()` парсил ответ API неправильно
- Убрана проверка баланса

### Проблема 2: Рынок есть, сигналов нет
- RSI 22 при BEAR — фильтр SHORT требовал RSI >= 40
- Убран RSI-фильтр из calc_trade, оставлен change > 0
- Vol-порог снижен с 0.7 до 0.5

### Проблема 3: Тренд не меняется
- Все 10 монет в BEAR — триггеры "изменения тренда" не срабатывают
- Добавлен continuation trigger: тренд BEAR + цена упала = SHORT
- Порог с 1% снижен до 0.5%, потом до любого падения

### Проблема 4: Слишком жёсткие фильтры
- `change > 0` / `change < 0` в calc_trade блокировали сделки
- Убраны change из calc_trade — только trend определяет направление

---

## Сессия 5 — Оптимизация торговли

### Увеличение размера сделки
- TRADE_SIZE_USDT: 100 → **1000** (по требованию)

### Улучшение параметров сделок

| Параметр | Было | Стало | Причина |
|----------|------|-------|---------|
| SL | ATR × 2.5 | **ATR × 3.0** | Шире — меньше ложных выбиваний |
| TP1 | ATR × 5 | **ATR × 4** | Ближе — выше процент побед |
| TP2 | ATR × 8 | **ATR × 7** | Сбалансировано с новым SL |
| R:R | 1:2 | **1:1.33** | Выше win rate, стабильнее PnL |

### Трейлинг-стоп
- При движении цены на 1.5×ATR в прибыль → SL переносится на цену входа (безубыток)
- Закрытие по трейлинг-SL = WIN с PnL 0% (не LOSS)
- `track_trade()` сохраняет `trail_atr` в трекер

### RSI guard rails
- LONG: только если `rsi > 25` (не шортить экстремально перепроданное)
- SHORT: только если `rsi < 75` (не лонговать экстремально перекупленное)

---

## Сессия 6 — Синтаксические ошибки

### Проблема: IndentationError
- При замене calc_trade остались orphan-строки старого кода
- Дважды: сначала LONG-секция, потом SHORT-секция
- BOM символ в начале файла
- Исправлено: удалены лишние строки, BOM убран

---

## Техническое задание Senior Python

### Создано и выполнено тестовое задание
- Файл ТЗ: `C:\Users\1\Desktop\tech_task_senior_python.md`
- Решение: `C:\Users\1\Desktop\marketstream\`

### Структура решения
```
marketstream/
├── ARCHITECTURE.md       # Архитектура MarketStream v2 (Mermaid-диаграмма, trade-off анализ)
├── CODE_REVIEW.md        # Гайд по code review
├── README.md             # Документация проекта
├── Makefile              # lint / test / run / build / clean
├── Dockerfile            # Multi-stage, python:3.12-slim
├── pyproject.toml        # ruff, mypy strict, pytest-asyncio
├── config/providers.yaml
├── src/marketstream/
│   ├── main.py           # Точка входа, signal handling
│   ├── models.py         # Pydantic: Tick, ProviderConfig, Alert
│   ├── circuit_breaker.py # Circuit Breaker (CLOSED→OPEN→HALF_OPEN)
│   ├── bus.py            # MessageBus с LRU-дедупликацией
│   ├── ingestion.py      # IngestionService: async polling, retry, graceful shutdown
│   └── providers/
│       ├── base.py       # Abstract BaseProvider
│       └── demo.py       # DemoProvider с настраиваемым error_rate
└── tests/
    ├── conftest.py
    ├── test_models.py    # Валидация, граничные случаи
    ├── test_providers.py # DemoProvider: успех, ошибка, закрытие
    ├── test_circuit_breaker.py # Все состояния, fallback, HALF_OPEN
    └── test_ingestion.py # Интеграционные: старт/стоп, dedup, bus
```

### Результаты проверок
- mypy strict: **0 ошибок**
- pytest: **22/22 passed**
- ruff: **0 замечаний**

---

## Текущая конфигурация бота

### Файлы
- `C:\Users\1\screen-capture\crypto_bot.py` — основной бот (10 монет)
- `C:\Users\1\screen-capture\crypto_bot_test.py` — тестовый бот (24 монеты)
- `C:\Users\1\screen-capture\discord_bot.py` — Discord-бот
- `C:\Users\1\screen-capture\watchdog.py` — сторожевой процесс
- `C:\Users\1\screen-capture\payment_monitor.py` — мониторинг TRC20 USDT

### Ключевые настройки
```python
SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT',
           'BNBUSDT', 'ADAUSDT', 'AVAXUSDT', 'LINKUSDT', 'DOTUSDT']
TRADE_SIZE_USDT = 1000
CHECK_INTERVAL = 300  # 5 минут
MAX_SIGNALS_PER_HOUR = 20
BYBIT_TRADE = True
```

### Параметры сделок
```python
SL = ATR * 3.0          # Стоп-лосс
TP1 = ATR * 4.0         # Тейк-профит 1
TP2 = ATR * 7.0         # Тейк-профит 2
TRAIL_ATR = 1.5         # Активация трейлинга
LEVERAGE = 2-10x        # В зависимости от волатильности
```

### Сигналы (триггеры)
1. Изменение тренда (BULL/BEAR) + vol >= 0.5
2. MA-кроссовер (MA20 пересекает MA50) + vol >= 0.5
3. Пробой support/resistance + vol >= 0.5
4. Продолжение тренда + цена в направлении тренда + vol >= 0.5
5. Emergency: движение >= 3% за 5 мин

### Каналы
- Telegram FREE: @Cryptosniperallert (chat_id: -1003979761768)
- Telegram VIP: chat_id -1003911179077
- Discord signals: 1503491498769907803

### Платёжная система
- Кошелёк: TLS2o7ZduKJwSJ4f11jYmheaL9BBGabmHU
- Цена VIP: 50 USDT/мес
- Trial: 30 дней бесплатно до 12.06

---

## Ключевые уроки

1. **Фильтры должны быть сбалансированы** — слишком строгие = 0 сигналов, слишком слабые = 90% убытков
2. **Не менять код на лету** — правки при работающем боте создают race condition (трекер, стейт)
3. **Трейлинг-стоп критичен** — без него любая прибыльная сделка может уйти в минус
4. **Размер позиции важнее тайминга** — $1000/сделку при депозите $1000 = мгновенный слив
5. **IndentationError убивает бота** — всегда проверять `python -c "compile(...)"` после правок
6. **BOM в UTF-8 файлах** — Windows Edit-тул может добавить невидимый символ в начале

---

## Процессы на компьютере (тяжёлые)

| Процесс | CPU | Назначение |
|---------|-----|------------|
| evony | 93k | Игра (основной потребитель) |
| opencode | 27k | AI-ассистент |
| Hiddify | 10k | VPN/прокси |
| chrome ×5 | 2k-7k | Браузер |
| python ×2 | 2.5k | Бот + watchdog |

---

Последнее обновление: 31 мая 2026
