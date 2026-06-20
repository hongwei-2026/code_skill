export interface CartItem {
  sku: string;
  qty: number;
}

export function totalPrice(items: CartItem[]): number {
  if (!items) throw new TypeError("items required");
  return items.reduce((sum, it) => {
    if (it.qty < 0) throw new RangeError("negative qty");
    if (!it.sku) throw new Error("missing sku");
    return sum + it.qty * 100;
  }, 0);
}
