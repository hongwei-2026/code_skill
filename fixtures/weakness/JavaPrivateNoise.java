package com.example.auth;

// Weakness: private 方法不应作为独立待测符号（通过 public API 覆盖）

public class TokenValidator {

    public boolean isValid(String token) {
        if (token == null || token.isEmpty()) {
            throw new IllegalArgumentException("token empty");
        }
        return decode(token) != null;
    }

    private String decode(String token) {
        return token.trim();
    }
}
