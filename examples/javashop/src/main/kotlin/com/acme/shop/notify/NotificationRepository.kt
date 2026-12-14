package com.acme.shop.notify

import org.springframework.data.jpa.repository.JpaRepository

interface NotificationRepository : JpaRepository<Notification, Long> {
    fun findByState(state: DeliveryState): List<Notification>
}
