import threading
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
