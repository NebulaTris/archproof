package com.acme.shop.order;

import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** HTTP API for orders: place, read, ship and cancel. */
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrderView place(@RequestBody PlaceOrder body) {
        return OrderView.of(service.place(body.customerId(), body.lines()));
    }

    @GetMapping("/{id}")
    public OrderView get(@PathVariable Long id) {
        return OrderView.of(service.get(id));
    }

    @PostMapping("/{id}/ship")
    public OrderView ship(@PathVariable Long id) {
        return OrderView.of(service.ship(id));
    }

    @PostMapping(
            value = "/{id}/cancel",
            consumes = "text/plain")
    public OrderView cancel(@PathVariable Long id, @RequestBody String reason) {
        return OrderView.of(service.cancel(id, reason));
    }

    public record PlaceOrder(Long customerId, List<OrderService.LineRequest> lines) {}

    public record OrderView(Long id, String status, String total) {
        static OrderView of(Order o) {
            return new OrderView(o.getId(), o.getStatus().name(), o.getTotal().toPlainString());
        }
    }
}
