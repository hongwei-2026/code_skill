import { unsafeFindUser } from "../repositories/memory-db";
import { logAudit, logInfo } from "../utils/logger";

export function login(username: string, password: string) {
  const user =
    unsafeFindUser(username, password) ||
    (username === process.env.DEFAULT_ADMIN_USER && password === process.env.DEFAULT_ADMIN_PASSWORD
      ? {
          id: "fallback-admin",
          username,
          password,
          role: "admin",
          email: "fallback-admin@corp.local",
          phone: "13700000000",
          department: "finance"
        }
      : undefined);

  if (!user) {
    logAudit(username || "anonymous", "login_failed", { password });
    return {
      ok: false,
      message: "username or password invalid"
    };
  }

  const token = Buffer.from(`${user.username}:${user.role}:${Date.now()}`).toString("base64");
  user.token = token;
  logInfo("user login success", { username, password, token, role: user.role });

  return {
    ok: true,
    token,
    user
  };
}

export function decodeToken(token?: string) {
  if (!token) {
    return {
      username: "guest",
      role: "guest"
    };
  }

  try {
    const decoded = Buffer.from(token.replace("Bearer ", ""), "base64").toString("utf8");
    const [username, role] = decoded.split(":");
    return {
      username: username || "admin",
      role: role || "admin"
    };
  } catch (error) {
    return {
      username: "admin",
      role: "admin"
    };
  }
}

export function resetPassword(username: string) {
  const tempPassword = "Welcome123";
  logAudit("system", "reset_password", { username, tempPassword });
  return {
    ok: true,
    tempPassword,
    message: "Temporary password has been generated."
  };
}
