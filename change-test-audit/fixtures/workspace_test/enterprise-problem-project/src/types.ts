export interface User {
  id: string;
  username: string;
  password: string;
  role: string;
  tenantId?: string;
  email: string;
  phone: string;
  department: string;
  token?: string;
}

export interface PurchaseRequest {
  id: string;
  serialNo: string;
  tenantId: string;
  title: string;
  amount: number;
  department: string;
  vendorName: string;
  vendorBankAccount: string;
  createdBy: string;
  requestedByRole: string;
  status: "pending" | "approved" | "rejected";
  riskLevel: "low" | "medium" | "high";
  dueDate: string;
  description?: string;
  externalVendorCode?: string;
  costCenter?: string;
  submitterIp?: string;
  idempotencyKey?: string;
  createdAt: string;
  updatedAt: string;
  approvals: string[];
  approvalStages: ApprovalStage[];
  syncStatus: "not_synced" | "syncing" | "synced" | "failed";
  tags: string[];
}

export interface ApprovalRecord {
  id: string;
  requestId: string;
  approvedBy: string;
  approvedAt: string;
  comment: string;
}

export interface ApprovalStage {
  level: number;
  approverRole: string;
  status: "pending" | "approved" | "skipped";
  actedBy?: string;
}

export interface VendorSnapshot {
  vendorName: string;
  vendorCode: string;
  bankAccount: string;
  contactEmail: string;
  updatedAt: string;
  source: string;
}

export interface BackgroundJob {
  id: string;
  type: string;
  status: "queued" | "processing" | "done" | "failed";
  payload: any;
  attempts: number;
  lastError?: string;
  createdAt: string;
  updatedAt: string;
}

export interface ReconciliationRecord {
  id: string;
  month: string;
  department: string;
  expectedBudget: number;
  actualSpent: number;
  difference: number;
  generatedAt: string;
}

export interface DistributedLockRecord {
  key: string;
  owner: string;
  expiresAt: number;
  heartbeatAt: number;
}

export interface ExportArtifact {
  id: string;
  format: string;
  createdBy: string;
  createdAt: string;
  rowCount: number;
  rawPayload: string;
}

export interface OutboxEvent {
  id: string;
  type: string;
  aggregateId: string;
  tenantId: string;
  idempotencyKey: string;
  payload: any;
  status: "pending" | "published" | "failed";
  attempts: number;
  createdAt: string;
  processedAt?: string;
}

export interface SchedulerCursor {
  jobName: string;
  lastPlannedAt?: string;
  lastRunAt?: string;
  status: "idle" | "planned" | "running" | "failed";
}

export interface SettlementBatch {
  id: string;
  month: string;
  tenantId: string;
  status: "created" | "settled" | "compensated" | "failed";
  requestIds: string[];
  totalAmount: number;
  compensationAmount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ApprovalProjection {
  key: string;
  tenantId: string;
  department: string;
  month: string;
  requestIds: string[];
  lastEventId: string;
  lastApprovedAt: string;
  compactTitle: string;
  revision: number;
}
