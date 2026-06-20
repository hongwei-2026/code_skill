// Weakness: class 内方法，regex 常漏检

export class UserService {
  constructor(private baseUrl: string) {}

  async loadUser(id: string): Promise<{ id: string }> {
    if (!id) throw new TypeError("id required");
    const res = await fetch(`${this.baseUrl}/users/${id}`);
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  }

  parseIds(raw: string): string[] {
    return raw.split(",").map((s) => s.trim()).filter(Boolean);
  }
}
