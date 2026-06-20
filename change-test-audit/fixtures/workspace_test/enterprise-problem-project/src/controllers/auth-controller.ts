import { Request, Response } from "express";
import { login, resetPassword } from "../services/auth-service";

export function loginController(req: Request, res: Response) {
  const result = login(req.body.username, req.body.password);
  res.status(result.ok ? 200 : 401).json(result);
}

export function resetPasswordController(req: Request, res: Response) {
  const result = resetPassword(req.body.username);
  res.json(result);
}
