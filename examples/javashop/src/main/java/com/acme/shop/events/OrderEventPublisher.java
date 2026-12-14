package com.acme.shop.events;

import com.acme.shop.order.Order;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

/** Publishes order events to Kafka, keyed by order id so one order's events stay in order. */
@Component
public class OrderEventPublisher {

    public static final String TOPIC = "shop.orders.v1";

    private final KafkaTemplate<String, String> kafka;

    public OrderEventPublisher(KafkaTemplate<String, String> kafka) {
        this.kafka = kafka;
    }

    public void orderPlaced(Order order) {
        send(order, "{\"type\":\"placed\",\"total\":\"" + order.getTotal() + "\"}");
    }

    public void statusChanged(Order order, String note) {
        char open = '{';
        String body = open + "\"type\":\"status\",\"status\":\"" + order.getStatus() + "\",\"note\":\"" + (note == null ? "" : note) + "\"}";
        send(order, body);
    }

    private void send(Order order, String json) {
        kafka.send(TOPIC, String.valueOf(order.getId()), json);
    }
}
