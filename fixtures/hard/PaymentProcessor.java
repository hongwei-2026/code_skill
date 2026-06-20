package com.example.payment;

import java.util.Optional;

public class PaymentProcessor {

    public Optional<Double> applyDiscount(double amount, String tier) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount negative");
        }
        switch (tier) {
            case "gold":
                return Optional.of(amount * 0.8);
            case "silver":
                return Optional.of(amount * 0.9);
            default:
                return Optional.empty();
        }
    }

    private static boolean isValidTier(String tier) {
        return "gold".equals(tier) || "silver".equals(tier);
    }
}
