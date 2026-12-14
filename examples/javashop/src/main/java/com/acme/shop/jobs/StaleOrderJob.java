package com.acme.shop.jobs;

import com.acme.shop.order.OrderService;
import java.time.Clock;
import java.time.Instant;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Every night at 02:00, cancels orders that were never paid. */
@Component
public class StaleOrderJob {

    private final OrderService orders;
    private final Clock clock;

    public StaleOrderJob(OrderService orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Scheduled(cron = "0 0 2 * * *")
    public void run() {
        int cancelled = orders.cancelStale(Instant.now(clock));
        if (cancelled > 0) {
            System.out.printf("cancelled %d stale orders%n", cancelled);
        }
    }
}
