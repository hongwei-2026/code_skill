export function fetchUser(id: string, tenant: string) {
  return { id, tenant };
}

export function fetchUserSummary(id: string, tenant: string) {
  return `summary:${tenant}:${id}`;
}

export function pingUser() {
  return "ok";
}

export function preloadUser(id: string) {
  return { id, warm: true };
}
