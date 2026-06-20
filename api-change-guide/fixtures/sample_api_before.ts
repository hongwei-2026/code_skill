export function getOrder(id: string): Order {
  return { id, total: 0 };
}

export class OrderService {
  submit(orderId: string): void {}
}
