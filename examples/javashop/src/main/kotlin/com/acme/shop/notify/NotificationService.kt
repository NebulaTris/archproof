package com.acme.shop.notify

import com.acme.shop.customer.CustomerService
import com.acme.shop.events.OrderEventPublisher
import org.springframework.kafka.annotation.KafkaListener
import org.springframework.stereotype.Service
import org.springframework.transaction.annotation.Transactional
import java.time.Instant

private const val MAX_ATTEMPTS = 3

/** Listens to order events and emails the customer, retrying a failed send up to MAX_ATTEMPTS times. */
@Service
class NotificationService(
    private val notifications: NotificationRepository,
    private val customers: CustomerService,
    private val email: EmailClient,
) {

    @KafkaListener(topics = [OrderEventPublisher.TOPIC], groupId = "notify")
    @Transactional
    fun onOrderEvent(key: String, payload: String) {
        val event = OrderEvent.parse(key, payload) ?: return
        val customer = customers.get(event.customerId)
        val n = notifications.save(Notification(customer = customer, orderId = event.orderId, template = event.template()))
        deliver(n)
    }

    @Transactional
    fun deliver(n: Notification) {
        when (n.state) {
            DeliveryState.QUEUED, DeliveryState.RETRYING -> {
                n.attempts += 1
                val result = email.send(n.customer.email, n.template, mapOf("order" to n.orderId.toString()))
                if (result.accepted) {
                    n.state = DeliveryState.SENT
                    n.sentAt = Instant.now()
                } else if (result.permanent || n.attempts >= MAX_ATTEMPTS) {
                    n.state = DeliveryState.FAILED
                } else {
                    n.state = DeliveryState.RETRYING
                }
            }
            else -> Unit // already final: { nothing to do }
        }
    }

    @Transactional
    fun skip(n: Notification) {
        require(n.state == DeliveryState.QUEUED) { "only a queued notification can be skipped" }
        n.state = DeliveryState.SKIPPED
    }

    fun retryAll() = notifications.findByState(DeliveryState.RETRYING).forEach { deliver(it) }
}

/** The part of an order event this module needs. The JSON is tiny, so it is read by hand. */
data class OrderEvent(val orderId: Long, val customerId: Long, val type: String) {
    fun template(): String = "order-$type"

    companion object {
        private val TYPE = Regex(""""type":"(\w+)"""")
        private val CUSTOMER = Regex(""""customer":(\d+)""")

        fun parse(key: String, json: String): OrderEvent? {
            val type = TYPE.find(json)?.groupValues?.get(1) ?: return null
            val customer = CUSTOMER.find(json)?.groupValues?.get(1)?.toLong() ?: return null
            return OrderEvent(key.toLong(), customer, type)
        }
    }
}
