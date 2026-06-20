// Common case: TypeScript utility with async and export

export async function fetchUser(id: string): Promise<{ id: string; name: string }> {
  if (!id) throw new TypeError("id required");
  const res = await fetch(`/api/users/${id}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export const parseIds = (raw: string): string[] => {
  if (!raw.trim()) return [];
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
};
