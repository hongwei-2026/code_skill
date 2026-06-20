/** Hard: 分布式步骤无补偿 — 任一步失败导致 PAID/SHIPPED 不一致 */

type Db = {
  find(id: string): Promise<{ id: string; amount: number }>;
  update(id: string, patch: Record<string, string>): Promise<void>;
};

type PayClient = { charge(amount: number): Promise<{ ok: boolean }> };
type Mq = { publish(topic: string, key: string): Promise<void> };
type Warehouse = { reserve(id: string): Promise<void>; ship(id: string): Promise<boolean> };

export async function placeOrder(orderId: string, db: Db, pay: PayClient, mq: Mq) {
  const order = await db.find(orderId);
  const paid = await pay.charge(order.amount);
  if (!paid.ok) {
    throw new Error("payment failed");
  }
  await db.update(orderId, { status: "PAID" });
  await mq.publish("shipment", orderId);
}

export async function onShipMessage(orderId: string, db: Db, wh: Warehouse) {
  await wh.reserve(orderId);
  const shipped = await wh.ship(orderId);
  if (shipped) {
    await db.update(orderId, { status: "SHIPPED" });
  }
}
