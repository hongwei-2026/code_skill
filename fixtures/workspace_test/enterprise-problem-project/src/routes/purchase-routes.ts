import { Router } from "express";
import {
  approvePurchaseController,
  bulkApprovePurchaseController,
  cacheDriftController,
  concurrentApprovalController,
  createPurchaseController,
  debugDumpController,
  exportMonthlyReportController,
  exportPagedController,
  importLegacyController,
  listPurchaseController,
  monthlyReportController,
  publishOutboxController,
  processJobsController,
  reconcileController,
  requestTimelineController,
  retryStormController,
  settlementPlanController,
  settlementRunController,
  submitPurchaseController,
  vendorSyncController
} from "../controllers/purchase-controller";

const purchaseRouter = Router();

purchaseRouter.get("/", listPurchaseController);
purchaseRouter.post("/", createPurchaseController);
purchaseRouter.post("/import", importLegacyController);
purchaseRouter.post("/vendors/sync", vendorSyncController);
purchaseRouter.post("/jobs/process", processJobsController);
purchaseRouter.post("/jobs/retry-storm", retryStormController);
purchaseRouter.post("/outbox/publish", publishOutboxController);
purchaseRouter.post("/reconcile", reconcileController);
purchaseRouter.post("/settlement/plan", settlementPlanController);
purchaseRouter.post("/settlement/run", settlementRunController);
purchaseRouter.post("/bulk-approve", bulkApprovePurchaseController);
purchaseRouter.post("/simulate-concurrency", concurrentApprovalController);
purchaseRouter.post("/reports/export", exportMonthlyReportController);
purchaseRouter.post("/reports/export-paged", exportPagedController);
purchaseRouter.get("/cache-drift", cacheDriftController);
purchaseRouter.post("/:id/approve", approvePurchaseController);
purchaseRouter.post("/:id/submit", submitPurchaseController);
purchaseRouter.get("/:id/timeline", requestTimelineController);
purchaseRouter.get("/reports/monthly", monthlyReportController);
purchaseRouter.get("/debug/dump", debugDumpController);

export default purchaseRouter;
