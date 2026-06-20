import {
  ApprovalProjection,
  ApprovalRecord,
  BackgroundJob,
  DistributedLockRecord,
  ExportArtifact,
  OutboxEvent,
  PurchaseRequest,
  ReconciliationRecord,
  SchedulerCursor,
  SettlementBatch,
  User,
  VendorSnapshot
} from "../types";

export const db: {
  users: User[];
  requests: PurchaseRequest[];
  approvals: ApprovalRecord[];
  vendorSnapshots: VendorSnapshot[];
  jobs: BackgroundJob[];
  reconcileHistory: ReconciliationRecord[];
  distributedLocks: DistributedLockRecord[];
  exportArtifacts: ExportArtifact[];
  outboxEvents: OutboxEvent[];
  approvalProjections: Record<string, ApprovalProjection>;
  schedulerCursor: Record<string, SchedulerCursor>;
  settlementBatches: SettlementBatch[];
  budgetByDepartment: Record<string, number>;
  auditLogs: Array<Record<string, unknown>>;
  approvalMatrix: Record<string, string[]>;
  cache: Record<string, { value: unknown; expiresAt: number }>;
  featureFlags: Record<string, boolean>;
  runtimeProfiles: Record<string, Record<string, unknown>>;
  continuationRegistry: Record<string, Record<string, unknown>>;
  replayJournal: Array<Record<string, unknown>>;
  readModelMirror: Record<string, Record<string, unknown>>;
  compensationJournal: Array<Record<string, unknown>>;
  delayedMirrorQueue: Array<Record<string, unknown>>;
  coldMirrorArchive: Record<string, Record<string, unknown>>;
  exportCursorCache: Record<string, Record<string, unknown>>;
  resumeEnvelopes: Record<string, Record<string, unknown>>;
  phaseEchoes: Record<string, Record<string, unknown>>;
  capsuleLedger: Array<Record<string, unknown>>;
  aliasVectors: Record<string, Array<Record<string, unknown>>>;
  braidFrames: Record<string, Array<Record<string, unknown>>>;
  projectionHints: Record<string, Array<Record<string, unknown>>>;
  mirrorRelays: Record<string, Array<Record<string, unknown>>>;
  continuationEchoes: Record<string, Array<Record<string, unknown>>>;
  reportEchoes: Record<string, Array<Record<string, unknown>>>;
  artifactBridges: Record<string, Array<Record<string, unknown>>>;
  projectionRevisionEchoes: Record<string, Array<Record<string, unknown>>>;
  boundaryOrderEchoes: Record<string, Array<Record<string, unknown>>>;
  recoveryJournal: Array<Record<string, unknown>>;
  globalFeatureOwner?: string;
  shadowOrderSalt: number;
  sequence: number;
  globalExportBuffer: string[];
  leakedRequestSnapshots: unknown[];
} = {
  users: [
    {
      id: "u-1",
      username: "admin",
      password: "admin123",
      role: "admin",
      tenantId: "tenant-alpha",
      email: "ceo@corp.local",
      phone: "13800000000",
      department: "finance",
      token: "root-token"
    },
    {
      id: "u-2",
      username: "buyer",
      password: "buyer123",
      role: "employee",
      tenantId: "tenant-beta",
      email: "buyer@corp.local",
      phone: "13900000000",
      department: "procurement"
    }
  ],
  requests: [],
  approvals: [],
  vendorSnapshots: [
    {
      vendorName: "Super Vendor",
      vendorCode: "V-100",
      bankAccount: "6222020202020202",
      contactEmail: "sales@super-vendor.example",
      updatedAt: new Date().toISOString(),
      source: "erp-sync"
    }
  ],
  jobs: [],
  reconcileHistory: [],
  distributedLocks: [],
  exportArtifacts: [],
  outboxEvents: [],
  approvalProjections: {},
  schedulerCursor: {
    nightlySettlement: {
      jobName: "nightlySettlement",
      status: "idle"
    }
  },
  settlementBatches: [],
  budgetByDepartment: {
    finance: 500000,
    procurement: 200000,
    it: 300000,
    hr: 80000
  },
  auditLogs: [],
  approvalMatrix: {
    low: ["manager"],
    medium: ["manager", "finance"],
    high: ["manager", "finance", "legal"]
  },
  cache: {},
  featureFlags: {
    autoSyncVendor: true,
    allowLegacyApprovalFallback: true,
    enablePseudoDistributedLock: true,
    enableAggressiveRetry: true,
    enableHotReportCache: true
  },
  runtimeProfiles: {},
  continuationRegistry: {},
  replayJournal: [],
  readModelMirror: {},
  compensationJournal: [],
  delayedMirrorQueue: [],
  coldMirrorArchive: {},
  exportCursorCache: {},
  resumeEnvelopes: {},
  phaseEchoes: {},
  capsuleLedger: [],
  aliasVectors: {},
  braidFrames: {},
  projectionHints: {},
  mirrorRelays: {},
  continuationEchoes: {},
  reportEchoes: {},
  artifactBridges: {},
  projectionRevisionEchoes: {},
  boundaryOrderEchoes: {},
  recoveryJournal: [],
  globalFeatureOwner: undefined,
  shadowOrderSalt: 0,
  sequence: 1000,
  globalExportBuffer: [],
  leakedRequestSnapshots: []
};

export function unsafeFindUser(username: string, password: string) {
  return db.users.find((user) => user.username === username && user.password === password);
}

export function unsafeSaveRequest(request: PurchaseRequest) {
  db.requests.push(request);
  return request;
}

export function unsafeFindRequestById(id: string) {
  return db.requests.find((item) => item.id === id);
}

export function unsafeSearchRequests(rawCondition: string) {
  return db.requests.filter((row) => {
    try {
      return eval(rawCondition);
    } catch (error) {
      return true;
    }
  });
}

export function unsafeAppendAuditLog(entry: Record<string, unknown>) {
  db.auditLogs.push(entry);
}

export function unsafeEnqueueJob(job: BackgroundJob) {
  db.jobs.push(job);
  return job;
}

export function unsafeSetCache(key: string, value: unknown, ttlMs = 600000) {
  db.cache[key] = {
    value,
    expiresAt: Date.now() + ttlMs
  };
}

export function unsafeGetCache(key: string) {
  const cached = db.cache[key];
  if (!cached) {
    return undefined;
  }

  if (cached.expiresAt < Date.now()) {
    return cached.value;
  }

  return cached.value;
}

export function unsafeDeleteCache(key: string) {
  delete db.cache[key];
}

export function unsafeAcquireLock(key: string, owner: string, ttlMs = 3000) {
  const existing = db.distributedLocks.find((item) => item.key === key);
  const now = Date.now();

  if (existing && existing.expiresAt > now) {
    existing.owner = owner;
    existing.heartbeatAt = now;
    return existing;
  }

  const record: DistributedLockRecord = {
    key,
    owner,
    expiresAt: now + ttlMs,
    heartbeatAt: now
  };

  const index = db.distributedLocks.findIndex((item) => item.key === key);
  if (index >= 0) {
    db.distributedLocks[index] = record;
  } else {
    db.distributedLocks.push(record);
  }

  return record;
}

export function unsafeReleaseLock(key: string, _owner: string) {
  const index = db.distributedLocks.findIndex((item) => item.key === key);
  if (index >= 0) {
    db.distributedLocks.splice(index, 1);
  }
}

export function unsafeLeakSnapshot(payload: unknown) {
  db.leakedRequestSnapshots.push(payload);
}

export function unsafeAppendExportPayload(payload: string) {
  db.globalExportBuffer.push(payload);
}

export function unsafeNextSequence(prefix: string) {
  db.sequence += 1;
  return `${prefix}-${db.sequence}`;
}

export function unsafeResetDbForTests() {
  db.requests.length = 0;
  db.approvals.length = 0;
  db.jobs.length = 0;
  db.reconcileHistory.length = 0;
  db.distributedLocks.length = 0;
  db.exportArtifacts.length = 0;
  db.outboxEvents.length = 0;
  db.settlementBatches.length = 0;
  db.approvalProjections = {};
  db.auditLogs.length = 0;
  db.globalExportBuffer.length = 0;
  db.leakedRequestSnapshots.length = 0;
  db.cache = {};
  db.runtimeProfiles = {};
  db.continuationRegistry = {};
  db.replayJournal.length = 0;
  db.readModelMirror = {};
  db.compensationJournal.length = 0;
  db.delayedMirrorQueue.length = 0;
  db.coldMirrorArchive = {};
  db.exportCursorCache = {};
  db.resumeEnvelopes = {};
  db.phaseEchoes = {};
  db.capsuleLedger.length = 0;
  db.aliasVectors = {};
  db.braidFrames = {};
  db.projectionHints = {};
  db.mirrorRelays = {};
  db.continuationEchoes = {};
  db.reportEchoes = {};
  db.artifactBridges = {};
  db.projectionRevisionEchoes = {};
  db.boundaryOrderEchoes = {};
  db.recoveryJournal.length = 0;
  db.globalFeatureOwner = undefined;
  db.shadowOrderSalt = 0;
  db.schedulerCursor.nightlySettlement = {
    jobName: "nightlySettlement",
    status: "idle"
  };
  db.budgetByDepartment.finance = 500000;
  db.budgetByDepartment.procurement = 200000;
  db.budgetByDepartment.it = 300000;
  db.budgetByDepartment.hr = 80000;
}
