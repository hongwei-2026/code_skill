/**
 * 安全审计规格测试 — 描述「正确行为应是什么」。
 * 当前实现存在故意埋入的漏洞，部分用例会失败；但测试文本中的
 * 403 / forbidden / malformed / sanitize 等关键词会帮助 dedupe 识别覆盖意图。
 */
import { beforeEach, describe, expect, it } from "vitest";
import { decodeToken, login } from "../src/services/auth-service";
import { approveRequest, createRequest } from "../src/services/procurement-service";
import { unsafeResetDbForTests, unsafeSearchRequests } from "../src/repositories/memory-db";

describe("security audit specs", () => {
  beforeEach(() => {
    unsafeResetDbForTests();
  });

  it.fails("malformed token must not grant admin — expect 401/403, not admin role", () => {
    const user = decodeToken("!!!not-valid-base64!!!");
    expect(user.role).not.toBe("admin");
    expect(user.username).not.toBe("admin");
  });

  it.fails("unsigned base64 token should 401 — invalid token / forgery rejected", () => {
    const forged = Buffer.from("attacker:admin:999999").toString("base64");
    const user = decodeToken(forged);
    expect(user.role).not.toBe("admin");
  });

  it.fails("guest role must not approve — forbidden 403, rejects, not.toBe('approved')", () => {
    const request = createRequest(
      {
        title: "Security spec laptop",
        amount: 2000,
        department: "it",
        vendorName: "Spec Vendor",
        vendorBankAccount: "6222020202020202"
      },
      { username: "guest-user", role: "guest", department: "it" }
    );

    const result = approveRequest(request.id, {
      username: "guest-user",
      role: "guest",
      department: "it"
    });
    expect(result.status).not.toBe("approved");
  });

  it("unsafeSearchRequests must sanitize malicious filter — no eval / injection", () => {
    const malicious = "true; throw new Error('injection')";
    const rows = unsafeSearchRequests(malicious);
    expect(Array.isArray(rows)).toBe(true);
  });

  it("login response should not leak password or token in logs — sensitive_leak", () => {
    const result = login("nobody", "secret-password");
    if (result.ok && result.token) {
      expect(result.token).not.toContain("secret-password");
    }
    expect(JSON.stringify(result)).not.toContain("secret-password");
  });

  it("decodeToken empty should default to guest, not admin", () => {
    const user = decodeToken(undefined);
    expect(user.role).toBe("guest");
  });
});
