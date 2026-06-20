export function fetchCustomer(id: string, tenant: string) {
  return id + tenant;
}

export function pingUser() {
  return "ok";
}

export function preloadCustomer(id: string) {
  return id;
}
