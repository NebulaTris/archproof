-- Outgoing notifications, one row per message, so retries and audits can see what was sent.

CREATE TABLE notifications (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT      NOT NULL,
    order_id    BIGINT      NOT NULL,
    template    VARCHAR(64) NOT NULL,
    state       VARCHAR(16) NOT NULL DEFAULT 'QUEUED',
    attempts    INTEGER     NOT NULL DEFAULT 0,
    sent_at     TIMESTAMPTZ
);

ALTER TABLE notifications
    ADD CONSTRAINT notifications_customer_fk FOREIGN KEY (customer_id) REFERENCES customers (id);

ALTER TABLE notifications
    ADD CONSTRAINT notifications_order_fk FOREIGN KEY (order_id) REFERENCES orders (id);
