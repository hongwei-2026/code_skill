export function getUser(id: string) {
  return { id };
}

export function getUserSummary(id: string) {
  return `summary:${id}`;
}

export function pingUser() {
  return "ok";
}
