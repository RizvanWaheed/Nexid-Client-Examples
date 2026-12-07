package com.nexid.examples.api;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/** Nexid example · Orders API: JWT access tokens validated offline, decisions from Nexid Authorization (AuthZEN). */
@SpringBootApplication
public class OrdersApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApiApplication.class, args);
    }
}
