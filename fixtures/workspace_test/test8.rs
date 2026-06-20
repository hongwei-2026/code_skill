use std::pin::Pin;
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
