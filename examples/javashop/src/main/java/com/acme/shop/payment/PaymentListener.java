package com.acme.shop.payment;

import com.acme.shop.order.OrderService;
import io.awspring.cloud.sqs.annotation.SqsListener;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** Reads payment confirmations from the payment provider's SQS queue and marks orders paid. */
@Component
public class PaymentListener {

    private static final Logger log = LoggerFactory.getLogger(PaymentListener.class);

    private final OrderService orders;

    public PaymentListener(OrderService orders) {
        this.orders = orders;
    }

    @SqsListener("${shop.payments.queue:payments-confirmed}")
    public void onPayment(PaymentConfirmed message) {
        log.info("payment {} confirmed", message.paymentRef());
        orders.markPaid(message.orderId(), message.paymentRef());
    }

    public record PaymentConfirmed(Long orderId, String paymentRef) {}
}
