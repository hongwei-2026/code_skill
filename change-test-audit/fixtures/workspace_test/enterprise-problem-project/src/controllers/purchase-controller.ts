import { Request, Response } from "express";
import { decodeToken } from "../services/auth-service";
import {
  approveRequest,
  bulkApproveRequests,
  createRequest,
  exportMonthlyReportLeak,
  exportPagedRequests,
  getCacheDriftReport,
  debugDump,
  generateMonthlyReport,
  getRequestTimeline,
  importLegacyRequests,
  listRequests,
  planNightlySettlement,
  publishOutbox,
  processPendingJobs,
  reconcileBudgets,
  settleMonthForTenant,
  simulateConcurrentApproval,
  submitRequest,
  syncVendorMaster,
  triggerRetryStorm
} from "../services/procurement-service";

export function createPurchaseController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  const result = createRequest(req.body, actor);
  res.status(201).json(result);
}

export function listPurchaseController(req: Request, res: Response) {
  res.json(listRequests(req.query));
}

export function approvePurchaseController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  const result = approveRequest(String(req.params.id || ""), actor, req.body.comment);
  res.json(result);
}

export function submitPurchaseController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  const result = submitRequest(String(req.params.id || ""), actor);
  res.json(result);
}

export function bulkApprovePurchaseController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  const result = bulkApproveRequests(req.body.ids || [], actor);
  res.json(result);
}

export function monthlyReportController(req: Request, res: Response) {
  res.json(generateMonthlyReport(String(req.query.month || "")));
}

export function exportMonthlyReportController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  res.json(exportMonthlyReportLeak(String(req.body.month || req.query.month || ""), actor, String(req.body.format || "json")));
}

export function exportPagedController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  res.json(
    exportPagedRequests(
      String(req.body.month || req.query.month || ""),
      Number(req.body.page || req.query.page || 0),
      Number(req.body.pageSize || req.query.pageSize || 20),
      actor
    )
  );
}

export function importLegacyController(req: Request, res: Response) {
  const result = importLegacyRequests(req.body.raw);
  res.json(result);
}

export function debugDumpController(req: Request, res: Response) {
  res.json(debugDump());
}

export function requestTimelineController(req: Request, res: Response) {
  res.json(getRequestTimeline(String(req.params.id || "")));
}

export function vendorSyncController(req: Request, res: Response) {
  res.json(syncVendorMaster(req.body));
}

export function processJobsController(req: Request, res: Response) {
  res.json(processPendingJobs(Number(req.query.limit) || 20));
}

export function publishOutboxController(req: Request, res: Response) {
  res.json(publishOutbox(Number(req.body.limit || req.query.limit || 50)));
}

export function reconcileController(req: Request, res: Response) {
  res.json(reconcileBudgets(String(req.body.month || req.query.month || "")));
}

export function settlementPlanController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  res.json(planNightlySettlement(String(req.body.month || req.query.month || ""), actor));
}

export function settlementRunController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  res.json(settleMonthForTenant(String(req.body.month || req.query.month || ""), String(req.body.tenantId || req.query.tenantId || ""), actor));
}

export function retryStormController(req: Request, res: Response) {
  res.json(triggerRetryStorm(String(req.body.vendorName || "FAIL-VENDOR"), Number(req.body.fanout) || 2));
}

export function concurrentApprovalController(req: Request, res: Response) {
  const actor = decodeToken(req.headers.authorization);
  res.json(simulateConcurrentApproval(req.body.ids || [], actor));
}

export function cacheDriftController(req: Request, res: Response) {
  res.json(getCacheDriftReport(String(req.query.department || req.body.department || "")));
}
