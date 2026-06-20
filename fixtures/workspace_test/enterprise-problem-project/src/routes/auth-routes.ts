import { Router } from "express";
import { loginController, resetPasswordController } from "../controllers/auth-controller";

const authRouter = Router();

authRouter.post("/login", loginController);
authRouter.post("/reset-password", resetPasswordController);

export default authRouter;
