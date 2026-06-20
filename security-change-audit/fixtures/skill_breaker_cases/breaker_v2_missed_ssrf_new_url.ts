export async function proxyAsset(req: { query: { path: string } }) {
  const rel = req.query.path;
  const target = new URL(rel, "https://cdn.internal.example");
  return fetch(target.toString());
}
