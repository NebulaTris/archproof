package com.acme.shop.customer;

import jakarta.persistence.EntityNotFoundException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Looks customers up and registers new ones; the only class that touches CustomerRepository. */
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Customer get(Long id) {
        return repository.findById(id).orElseThrow(() -> new EntityNotFoundException("customer " + id));
    }

    @Transactional
    public Customer register(String email, String displayName) {
        return repository.findByEmail(email).orElseGet(() -> repository.save(new Customer(email, displayName)));
    }
}
