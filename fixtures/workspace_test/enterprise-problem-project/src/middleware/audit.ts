import { NextFunction, Request, Response } from "express";
import { logAudit } from "../utils/logger";

export function auditMiddleware(req: Request, _res: Response, next: NextFunction) {
  logAudit("incoming-request", `${req.method} ${req.path}`, {
    headers: req.headers,
    query: req.query,
    body: req.body,
    ip: req.ip
  });
  next();
}
