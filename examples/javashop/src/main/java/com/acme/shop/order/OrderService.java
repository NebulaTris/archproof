package com.acme.shop.order;

import com.acme.shop.customer.Customer;
import com.acme.shop.customer.CustomerService;
import com.acme.shop.events.OrderEventPublisher;
import jakarta.persistence.EntityNotFoundException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Places orders and moves them through their status, publishing an event at every change. */
@Service
public class OrderService {

    private static final Duration PAYMENT_WINDOW = Duration.ofHours(24);

    private final OrderRepository orders;
    private final CustomerService customers;
    private final OrderEventPublisher events;

    public OrderService(OrderRepository orders, CustomerService customers, OrderEventPublisher events) {
        this.orders = orders;
        this.customers = customers;
        this.events = events;
    }

    @Transactional
    public Order place(Long customerId, List<LineRequest> lines) {
        Customer customer = customers.get(customerId);
        Order order = new Order(customer);
        for (LineRequest l : lines) {
            order.addLine(l.sku(), l.quantity(), l.unitPrice());
        }
        Order saved = orders.save(order);
        events.orderPlaced(saved);
        return saved;
    }

    @Transactional
    public Order markPaid(Long orderId, String paymentRef) {
        Order order = get(orderId);
        if (order.getStatus() != OrderStatus.NEW) {
            throw new IllegalStateException("order " + orderId + " is " + order.getStatus() + ", not NEW");
        }
        order.setStatus(OrderStatus.PAID);
        events.statusChanged(order, paymentRef);
        return order;
    }

    @Transactional
    public Order ship(Long orderId) {
        Order order = get(orderId);
        if (order.getStatus() == OrderStatus.PAID) {
            order.setStatus(OrderStatus.SHIPPED);
            events.statusChanged(order, null);
        }
        return order;
    }

    @Transactional
    public Order cancel(Long orderId, String reason) {
        Order order = get(orderId);
        switch (order.getStatus()) {
            case NEW, PAID -> order.setStatus(OrderStatus.CANCELLED);
            default -> throw new IllegalStateException("cannot cancel a " + order.getStatus() + " order");
        }
        events.statusChanged(order, reason);
        return order;
    }

    /** Called by the nightly job: cancels orders nobody paid for in time. */
    @Transactional
    public int cancelStale(Instant now) {
        List<Order> stale = orders.findStaleUnpaid(now.minus(PAYMENT_WINDOW));
        stale.forEach(o -> cancel(o.getId(), "payment window expired"));
        return stale.size();
    }

    public Order get(Long orderId) {
        return orders.findById(orderId).orElseThrow(() -> new EntityNotFoundException("order " + orderId));
    }

    public record LineRequest(String sku, int quantity, java.math.BigDecimal unitPrice) {}
}
