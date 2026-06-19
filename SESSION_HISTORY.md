# Crypto Signal Bot — Полная история проекта

## Контекст
Мы создали торгового бота для биржи Bybit, который:
- Следит за рынком через Bybit API (RSI, MA, ATR, объемы)
- Генерирует сигналы LONG/SHORT с Entry, SL, TP, Risk/Reward
- Отправляет сигналы в Telegram-каналы (бесплатный + VIP) — оба чата
- Дублирует сигналы в Discord-канал
- Принимает платежи в USDT (TRC20), отслеживает через TronGrid API

## Улучшения (сессия май 2026)

### Исправления багов
- build_digest() — добавлена функция в crypto_bot.py и crypto_bot_test.py
- Discord async — синхронные requests заменены на asyncio.to_thread, убраны блокировки event loop
- Мёртвый код — удалён дублирующий vol_ratio-фильтр в обоих ботах

### Сигналы — пороги снижены
- RSI oversold: 25 -> 30
- RSI overbought: 75 -> 70
- vol_ratio filter: >= 1.5 -> >= 0.7
- Emergency move: >= 5% -> >= 3%
- Новые триггеры: MA-кроссоверы, пробой support/resistance

### Надёжность
- Retry API — bybit() и bb() делают 3 попытки с задержкой 2с
- Лог рынка — каждый цикл: BULL:N BEAR:N | Avg RSI:X | Vol:Xx | Signals:N/20
- Watchdog переписан — следит за каждым ботом по PID, логирует запуски/падения

### Новая команда
- /status — живой PnL открытых позиций, сводка рынка, винрейт, статистика

### Авто-закрытие сделок
- Функция check_trades() уже была — проверяет TP/SL каждые 5 мин, логирует закрытия

---

## Улучшения (сессия июнь 2026)

### 1. Убраны лимиты сигналов
- Удалён MAX_SIGNALS_PER_HOUR = 20 из crypto_bot.py и crypto_bot_test.py
- Удалён лимит signal_count >= 10 из discord_bot.py
- Лог изменён: "Signals:N/20" -> "Signals:N"

### 2. Лимит сделок на монету
- Было: 1 сделка на монету (has_open_position блокировал любую вторую)
- Стало: 3 сделки на монету (DCA — усреднение входа)
- has_open_position() переписан: теперь count_open_positions() >= 3
- Функция вызывается в цикле сигналов crypto_bot.py:1043

### 3. Трейлинг-стоп (динамический)
Было: одноразовый breakeven — при 1.5×ATR в профит SL=entry и всё.
Стало: динамический трейлинг:
- Активация: цена проходит 1.5×ATR от точки входа
- LONG: SL = max(текущий SL, price - trail_dist), только вверх
- SHORT: SL = min(текущий SL, price + trail_dist), только вниз
- trail_dist = trail_atr × ATR (trail_atr = 1.5)
- При новом движении в прибыль SL подтягивается — фиксирует профит

### 4. Трейлинг-профит (динамический)
Новый механизм, раньше не было:
- Поле trail_tp_atr = 1.0 добавлено в calc_trade() и track_trade()
- Активация: цена достигает TP1 (вместо закрытия)
- LONG: trailTP = max(текущий trailTP, price - tp_trail_dist), только вверх
- SHORT: trailTP = min(текущий trailTP, price + tp_trail_dist), только вниз
- Закрытие: цена откатывается до trailTP -> WIN с меткой TRAIL
- Фиксированный TP2 сохранён для быстрого выхода

### 5. DCA + частичное закрытие
Механика при 3 сделках на одну монету:
- Сделка 1: open_position() ставит SL/TP на бирже
- Сделка 2: clear_sl_tp() сбрасывает стопы биржи, открывает БЕЗ стопов
- Сделка 3: тоже без стопов на бирже
- На бирже: одна объединённая позиция, стопов нет (всё через check_trades)
- Трекер: 3 отдельные записи со своими SL, TP, trail-состояниями
- Закрытие: check_trades закрывает части (по qty каждой сделки) через close_position
- Трейлинг-TP и трейлинг-SL работают независимо для каждой из 3 записей

Новые функции:
- clear_sl_tp(sym, side) — сброс SL/TP на бирже через /v5/position/trading-stop
- count_open_positions(sym) — подсчёт открытых сделок по монете

### 6. Параметры сделок (текущие)
- Размер: фиксированный $500 на сделку (TRADE_SIZE_USDT = 500)
- Плечо: динамическое 20/15/10/5/3 по ATR%
- Монеты: ETH, BTC, SOL, BNB, DOGE, ADA, AVAX, DOT, LINK, XRP (10 шт.)
- BYBIT_TRADE = True
- Депозит (аналитика): $1000, риск 2% (calc_pnl.py)

### 7. Структура выходов из сделки (приоритет)
1. TP2 фикс. — сразу WIN
2. Трейлинг-TP — активация при TP1, дистанция 1.0×ATR, закрытие TRAIL
3. Трейлинг-SL — активация 1.5×ATR в профит, динамика, закрытие WIN (безубыток)
4. Исходный SL — до активации трейлинга, закрытие LOSS

---

## Структура проекта
Папка: C:\Users\1\screen-capture\

### Основные боты
- crypto_bot.py — Telegram-бот. 10 монет, сигналы в оба канала, команды /pay /check /ref /top /coin /stats /status /help
- crypto_bot_test.py — Тестовый вариант. 24 монеты, без трекинга
- discord_bot.py — Discord-бот. Сигналы, дайджесты, команды !top !help
- watchdog.py — Сторожевой процесс. Следит за PID каждого бота, перезапускает упавший

### Платёжная система
- payment_monitor.py — Мониторинг TRC20 USDT через TronGrid API
- Кошелёк: TLS2o7ZduKJwSJ4f11jYmheaL9BBGabmHU

### Трекинг сделок
- trade_tracker.json — Сделки (entry, SL, TP, status, result_pct)
- signal_stats.json — Счётчик сигналов по монетам
- calc_pnl.py — PnL расчёт ($1000 депозит, риск 2%)
- read_stats.py — Статистика из trade_tracker.json

### Ключи API (захардкожены, .env нет)
- Telegram: 8603389749:AAEaPJCZ9YwHwtPohfd-QpOlfsN9kHyPr4s
- Discord: MTUwMzQ4MTUwMTE5MzQ3MDA2Mw...
- Bybit ref: https://www.bybit.com/invite?ref=WQQQ87

### Каналы
- Telegram FREE: @Cryptosniperallert (chat_id: -1003979761768)
- Telegram VIP: chat_id -1003911179077
- Discord signals: 1503491498769907803

---

## Текущее состояние (08.06.2026)
- Бот запущен, PID 14296
- DCA: до 3 сделок на монету
- Трейлинг-SL динамический (1.5×ATR)
- Трейлинг-TP динамический (1.0×ATR)
- Частичное закрытие через check_trades
- Telegram-отправка падает (httpx.ConnectError) — сеть, на трейдинг не влияет

## Дальнейшие улучшения
- Полноценный авто-трейдинг с Bybit API ключами (пока TRADE_SIZE_USDT из депозита)
- requirements.txt, .env, git-репо
- Дашборд с графиками
- Авто-запуск при старте Windows (.bat)
- Синхронизация времени с Bybit сервером при ошибках timestamp

## Profi.ru
Пользователь зарегистрирован на Profi.ru как специалист. Может брать заказы по:
- Разработка чат-ботов (Telegram, Discord)
- Python-разработка, автоматизация
- Создание сайтов, дашбордов
- Парсинг, API-интеграции

---
Последнее обновление: 8 июня 2026
