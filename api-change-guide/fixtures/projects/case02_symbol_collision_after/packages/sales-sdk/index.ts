export function getTicket(id: string, tenant: string) {
  return "sales-" + tenant + "-" + id;
}
