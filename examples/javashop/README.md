# javashop

A tiny Spring Boot order service in Java and Kotlin, written from scratch as an [Archproof](https://github.com/NebulaTris/archproof) demo.
MIT licensed. It is not meant to be built or run: it exists so the scaffold has a realistic JVM repo to read.

What is in it, and what the scaffold finds:

- `order/`, `customer/`: REST controller, services and Spring Data repositories, with JPA entities
  `Order`, `OrderLine` and `Customer` (an **ERD** view with `@ManyToOne` / `@OneToMany` relations).
- `OrderStatus`: `NEW → PAID → SHIPPED`, `NEW/PAID → CANCELLED`, each change guarded in `OrderService`
  (a **lifecycle** view; the transitions come from guarded `setStatus(...)` calls only).
- `events/`: publishes order events to Kafka; `payment/`: an `@SqsListener` that marks orders paid;
  `jobs/`: a `@Scheduled` job that cancels unpaid orders.
- `notify/` (Kotlin): a `@KafkaListener` that emails customers, a Kotlin JPA entity with
  constructor properties, and a `DeliveryState` enum whose transitions are guarded by `when`.
- `src/main/resources/db/migration/`: Flyway migrations that the scaffold merges into the ERD
  (foreign keys the entities don't declare, such as `notifications.order_id`).

Try it from the repo root:

```bash
ARCHPROOF_HOME=$TMPDIR/ap-home python3 skills/archproof/scripts/scaffold.py examples/javashop --out $TMPDIR/javashop.json
```
