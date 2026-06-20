package main

import "sync"

// fanIn merges inputs; closing out while senders still run causes panic/send-on-closed.
func fanIn(inputs []<-chan int, done <-chan struct{}) <-chan int {
	out := make(chan int)
	var wg sync.WaitGroup
	for _, ch := range inputs {
		wg.Add(1)
		go func(c <-chan int) {
			defer wg.Done()
			for v := range c {
				select {
				case out <- v:
				case <-done:
					return
				}
			}
		}(ch)
	}
	go func() {
		wg.Wait()
		close(out)
	}()
	return out
}

func worker(id int, out chan<- int, stop <-chan struct{}) {
	for i := 0; i < 1000; i++ {
		select {
		case out <- id*1000 + i:
		case <-stop:
			return
		}
	}
}
