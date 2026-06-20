#!/usr/bin/env python3
"""One-shot: populate fixtures/workspace_test for self_test in publish package."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "fixtures" / "workspace_test"
SRC_ENT = Path(__file__).resolve().parent.parent.parent / "test" / "enterprise-problem-project"
SRC_HARD = Path(__file__).resolve().parent.parent.parent / "test" / "hard"

FIXTURES: dict[str, str] = {
    "test1.py": '''import threading
import time

class BankAccount:
    def __init__(self, balance=0):
        self.balance = balance
        self._lock = threading.Lock()

    def deposit(self, amount):
        with self._lock:
            temp = self.balance
            time.sleep(0.001)
            self.balance = temp + amount

    def withdraw(self, amount):
        if self.balance >= amount:
            time.sleep(0.001)
            with self._lock:
                self.balance -= amount
                return True
        return False

    def transfer(self, target, amount):
        if id(self) < id(target):
            first, second = self._lock, target._lock
        else:
            first, second = target._lock, self._lock
        with first:
            time.sleep(0.001)
            with second:
                if self.balance >= amount:
                    self.balance -= amount
                    target.balance += amount
                    return True
        return False

def do_transfers(acc1, acc2):
    for _ in range(100):
        acc1.transfer(acc2, 10)
        acc2.transfer(acc1, 5)
''',
    "test3.js": '''async function fetchUserData(userIds) {
    const results = [];
    for (var i = 0; i < userIds.length; i++) {
        const promise = new Promise((resolve, reject) => {
            setTimeout(() => {
                if (userIds[i] < 0) {
                    reject(new Error(`Invalid id: ${userIds[i]}`));
                } else {
                    resolve({ id: userIds[i], name: `User${userIds[i]}` });
                }
            }, Math.random() * 10);
        });
        promise.catch(err => console.warn('Skipping error:', err.message));
        results.push(await promise);
    }
    return results;
}
''',
    "test2-cpp.txt": '''#include <vector>
#include <functional>
#include <memory>

class Subscriber {
public:
    virtual void onEvent() { delete this; }
};

class Publisher {
    std::vector<std::reference_wrapper<Subscriber>> subs;
public:
    void subscribe(Subscriber& s) { subs.emplace_back(s); }
    void publish() {
        auto snapshot = subs;
        for (auto& ref : snapshot) {
            ref.get().onEvent();
        }
    }
};
''',
    "test.go": '''package main

import (
    "context"
    "fmt"
    "sync"
    "time"
)

type RateLimiter struct {
    mu      sync.Mutex
    buckets map[string]*tokenBucket
}

type tokenBucket struct {
    tokens chan struct{}
}

func NewRateLimiter(maxKeys int) *RateLimiter {
    return &RateLimiter{buckets: make(map[string]*tokenBucket, maxKeys)}
}

func (r *RateLimiter) Acquire(ctx context.Context, key string, timeout time.Duration) error {
    r.mu.Lock()
    bucket, ok := r.buckets[key]
    if !ok {
        bucket = &tokenBucket{tokens: make(chan struct{}, 1)}
        bucket.tokens <- struct{}{}
        r.buckets[key] = bucket
    }
    r.mu.Unlock()
    select {
    case <-bucket.tokens:
        return nil
    case <-time.After(timeout):
        return fmt.Errorf("rate limited: %s", key)
    case <-ctx.Done():
        return ctx.Err()
    }
}

func (r *RateLimiter) Release(key string) {
    r.mu.Lock()
    bucket := r.buckets[key]
    r.mu.Unlock()
    select {
    case bucket.tokens <- struct{}{}:
    default:
    }
}

func process(keys []string, r *RateLimiter) {
    var wg sync.WaitGroup
    for _, k := range keys {
        wg.Add(1)
        go func(key string) {
            defer wg.Done()
            _ = r.Acquire(context.Background(), key, time.Second)
            r.Release(key)
        }(k)
    }
    wg.Wait()
}
''',
    "tset6.py": '''import asyncio
from typing import AsyncIterator

class AsyncDataFetcher:
    async def fetch_data(self) -> AsyncIterator[str]:
        try:
            for url in ("http://a", "http://b", "http://c"):
                yield url
        finally:
            await self._cleanup()

    async def _cleanup(self):
        await asyncio.sleep(0.01)

async def process_urls(urls):
    fetcher = AsyncDataFetcher()
    async for item in fetcher.fetch_data():
        if item.endswith("b"):
            break
''',
    "tset7.js": '''import React, { useState, useEffect, useCallback } from "react";

export function LiveStockTicker({ symbol, onPriceUpdate }) {
  const [price, setPrice] = useState(0);

  const handlePriceChange = (next) => {
    setPrice(next);
    onPriceUpdate(symbol, next);
  };

  useEffect(() => {
    const timer = setInterval(() => handlePriceChange(price + 1), 1000);
  }, []);

  const onTick = useCallback(() => {
    onPriceUpdate(symbol, price);
  }, []);

  return <div onClick={onTick}>{symbol}: {price}</div>;
}

export function App() {
  return <LiveStockTicker symbol="AAPL" onPriceUpdate={() => {}} />;
}
''',
    "test7-cpp.txt": '''#include <atomic>
#include <thread>

struct Node {
    int value;
    Node* next;
};

class LockFreeStack {
    std::atomic<Node*> head{nullptr};
public:
    void push(int v) {
        Node* n = new Node{v, head.load()};
        while (!head.compare_exchange_weak(n->next, n)) {}
    }
    bool pop(int& out) {
        Node* old = head.load();
        while (old && !head.compare_exchange_weak(old, old->next)) {}
        if (!old) return false;
        out = old->value;
        delete old;
        return true;
    }
};

void test() {
    LockFreeStack s;
    std::thread t1([&] { for (int i = 0; i < 100; ++i) s.push(i); });
    std::thread t2([&] {
        int v;
        while (s.pop(v)) {}
    });
    t1.join();
    t2.join();
}
''',
    "test8.rs": '''use std::pin::Pin;
use std::task::{Context, Poll};

struct SelfReferential {
    data: String,
    ptr: *const String,
}

impl SelfReferential {
    fn new(data: String) -> Self {
        let mut s = Self { data, ptr: std::ptr::null() };
        s.ptr = &s.data as *const String;
        s
    }
}

struct TimerFuture {
    inner: Pin<Box<SelfReferential>>,
}

impl std::future::Future for TimerFuture {
    type Output = ();
    fn poll(self: Pin<&mut Self>, _cx: &mut Context<'_>) -> Poll<()> {
        let this = unsafe { self.get_unchecked_mut() };
        let _ = unsafe { &*this.inner.ptr };
        Poll::Ready(())
    }
}

fn reset_timer() -> TimerFuture {
    TimerFuture {
        inner: unsafe { Pin::new_unchecked(Box::new(SelfReferential::new("tick".into()))) },
    }
}
''',
    "tewst9.java": '''import org.springframework.transaction.annotation.Transactional;
import org.springframework.kafka.core.KafkaTemplate;

public class OrderSagaService {
    private final KafkaTemplate<String, String> kafkaTemplate;
    private final PaymentClient paymentClient;

    public OrderSagaService(KafkaTemplate<String, String> kafkaTemplate, PaymentClient paymentClient) {
        this.kafkaTemplate = kafkaTemplate;
        this.paymentClient = paymentClient;
    }

    @Transactional
    public void processPaymentAndShip(String orderId, double amount) {
        paymentClient.charge(amount);
        jdbcTemplate.update("UPDATE orders SET status=? WHERE id=?", "PAID", orderId);
        kafkaTemplate.send("shipment", orderId);
    }

    @KafkaListener(topics = "shipment")
    public void handleShipment(String orderId) {
        jdbcTemplate.update("UPDATE orders SET status=? WHERE id=?", "SHIPPED", orderId);
    }
}
''',
}


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / "hard").mkdir()

    for name, content in FIXTURES.items():
        (OUT / name).write_text(content, encoding="utf-8", newline="\n")

    for name in ("hard_cancel.py", "hard_saga.ts", "hard_channel.go"):
        src = SRC_HARD / name
        if src.is_file():
            shutil.copy2(src, OUT / "hard" / name)

    ent_out = OUT / "enterprise-problem-project"
    if SRC_ENT.is_dir():
        for sub in ("src", "tests"):
            src_sub = SRC_ENT / sub
            if src_sub.is_dir():
                shutil.copytree(src_sub, ent_out / sub)
    else:
        ent_out.mkdir(parents=True)
        (ent_out / "src" / "services").mkdir(parents=True)
        (ent_out / "src" / "repositories").mkdir(parents=True)
        (ent_out / "tests").mkdir(parents=True)
        print("WARN: enterprise-problem-project not found; minimal stub only")

    print(f"Wrote workspace_test fixtures to {OUT}")


if __name__ == "__main__":
    main()
