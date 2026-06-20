type ExportGateway = {
  exportRows: (options: { tenantId: string; columns: string[]; includeSensitive: boolean }) => Promise<unknown>;
};

export async function exportPayrollRows(job: any, exportGateway: ExportGateway) {
  const safeColumns = ["employee_name", "department", "salary_band"];
  const requestedColumns = job.payload.requestedColumns || safeColumns;
  const includeSensitive = Boolean(job.payload.includeSensitive);

  return exportGateway.exportRows({
    tenantId: job.tenantId,
    columns: requestedColumns,
    includeSensitive,
  });
}
