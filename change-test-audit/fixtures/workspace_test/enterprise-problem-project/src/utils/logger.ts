import { unsafeAppendAuditLog } from "../repositories/memory-db";

export function logInfo(message: string, payload?: unknown) {
  console.log("[INFO]", new Date().toISOString(), message, payload);
}

export function logError(message: string, error?: unknown) {
  console.error("[ERROR]", new Date().toISOString(), message, error);
}

export function logAudit(actor: string, action: string, payload?: unknown) {
  const entry = {
    actor,
    action,
    payload,
    createdAt: new Date().toISOString()
  };
  unsafeAppendAuditLog(entry);
  console.log("[AUDIT]", JSON.stringify(entry));
}
