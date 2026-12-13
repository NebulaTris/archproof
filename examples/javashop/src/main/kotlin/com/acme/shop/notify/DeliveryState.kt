package com.acme.shop.notify

/** Where an outgoing notification is: queued, sent, failed for good after retries, or skipped. */
enum class DeliveryState(val terminal: Boolean) {
    QUEUED(false),
    SENT(true),
    RETRYING(false),
    FAILED(true),
    SKIPPED(true);
}
