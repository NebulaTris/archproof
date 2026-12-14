package com.acme.shop.notify

import com.acme.shop.customer.Customer
import jakarta.persistence.Column
import jakarta.persistence.Entity
import jakarta.persistence.EnumType
import jakarta.persistence.Enumerated
import jakarta.persistence.GeneratedValue
import jakarta.persistence.GenerationType
import jakarta.persistence.Id
import jakarta.persistence.JoinColumn
import jakarta.persistence.ManyToOne
import jakarta.persistence.Table
import java.time.Instant

/** One message to one customer about one order; kept so retries and audits can see what was sent. */
@Entity
@Table(name = "notifications")
class Notification(
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    val id: Long? = null,

    @ManyToOne(optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    val customer: Customer,

    @Column(name = "order_id", nullable = false)
    val orderId: Long,

    @Column(nullable = false)
    val template: String,

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    var state: DeliveryState = DeliveryState.QUEUED,

    var attempts: Int = 0,
) {
    @Column(name = "sent_at")
    var sentAt: Instant? = null

    fun describe(): String = "notification $id for order $orderId: ${state.name} after $attempts attempts"
}
