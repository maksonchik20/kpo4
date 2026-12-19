# ВышМаркет

```bash
docker compose up --build
```

В [Swagger](http://localhost:8080/docs) создай счёт, пополни его и оформи заказ с тем же `user_id`. Суммы в копейках.

## Оплата

У Orders и Payments отдельные базы SQLite. Все запросы идут через Gateway.

1. Orders сохраняет заказ в `orders` и запрос на оплату в `outbox` одной транзакцией. API сразу возвращает `NEW`. Воркер отправляет запрос в очередь RabbitMQ `payment.requested`.
2. Payments в одной транзакции добавляет `order_id` в `inbox`, пробует списать деньги и пишет результат в `outbox`. Остаток проверяется при списании в том же `UPDATE`.
3. По ответу из `payment.result` Orders меняет `NEW` на `FINISHED` или `CANCELLED`. Повторный ответ не меняет статус.

## Сбои и повторы

Оба сервиса удаляют запись из Outbox только после подтверждения RabbitMQ. Если связь оборвётся раньше, воркер повторит отправку (Transactional Outbox).

Payments подтверждает обработку после коммита. При повторной доставке уникальный ключ `order_id` в Inbox защищает от второго списания (Transactional Inbox).
