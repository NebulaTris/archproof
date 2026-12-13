package com.acme.shop.order;

import java.time.Instant;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<Order, Long> {

    List<Order> findByCustomerIdOrderByCreatedAtDesc(Long customerId);

    /** Orders still waiting for payment after the cutoff; the braces in the text block must not count. */
    @Query("""
            select o from Order o
            where o.status = com.acme.shop.order.OrderStatus.NEW
              and o.createdAt < :cutoff
            -- { not a block }
            """)
    List<Order> findStaleUnpaid(@Param("cutoff") Instant cutoff);
}
