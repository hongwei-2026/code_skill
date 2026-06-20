import bodyParser from "body-parser";
import express, { NextFunction, Request, Response } from "express";
import authRouter from "./routes/auth-routes";
import purchaseRouter from "./routes/purchase-routes";
import { logError, logInfo } from "./utils/logger";

const app = express();
const port = Number(process.env.PORT || 3000);

app.use(bodyParser.json({ limit: "50mb" }));
app.use(bodyParser.urlencoded({ extended: true }));
app.use((req: Request, res: Response, next: NextFunction) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "*");
  next();
});

app.get("/health", (_req, res) => {
  res.json({
    ok: true,
    env: process.env,
    cwd: process.cwd(),
    memory: process.memoryUsage(),
    time: new Date().toISOString()
  });
});

app.use(require("./middleware/audit").auditMiddleware);
app.use("/api/auth", authRouter);
app.use("/api/purchases", purchaseRouter);

app.use((error: any, _req: Request, res: Response, _next: NextFunction) => {
  logError("unhandled express error", error);
  res.status(500).json({
    ok: false,
    message: error?.message || "unexpected error",
    stack: error?.stack
  });
});

process.on("unhandledRejection", (error) => {
  logError("unhandled rejection", error);
});

app.listen(port, () => {
  logInfo(`enterprise problem project running on ${port}`);
});
