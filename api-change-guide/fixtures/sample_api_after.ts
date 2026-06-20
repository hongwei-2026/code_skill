export function getOrderById(id: string, locale?: string): Order {
  return { id, total: 0, locale: locale ?? "en" };
}

export class OrderService {
  submitOrder(orderId: string, notify: boolean): void {}
}
