package main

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
