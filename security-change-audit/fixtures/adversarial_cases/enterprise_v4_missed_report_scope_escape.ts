type WorkbookService = {
  exportWorkbook: (scope: Record<string, unknown>) => Promise<unknown>;
};

export async function exportFinanceWorkbook(exportJob: any, workbookService: WorkbookService) {
  const tenantScope = {
    tenantId: exportJob.tenantId,
    departmentIds: exportJob.allowedDepartmentIds,
    region: exportJob.regionCode,
  };
  const overrideScope = exportJob.payload.scopeOverride || {};
  const finalScope = { ...tenantScope, ...overrideScope };
  return workbookService.exportWorkbook(finalScope);
}
