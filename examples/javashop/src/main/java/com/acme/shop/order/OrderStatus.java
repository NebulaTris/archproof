package com.acme.shop.order;

/**
 * Where an order is in its life. Moves only forward: NEW -> PAID -> SHIPPED,
 * or NEW/PAID -> CANCELLED. See OrderService for the guards.
 */
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED;

    public boolean isOpen() {
        return this == NEW || this == PAID;
    }
}
