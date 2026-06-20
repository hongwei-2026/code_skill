export async function healthProbe() {
  return fetch("https://status.internal.example/health");
}
