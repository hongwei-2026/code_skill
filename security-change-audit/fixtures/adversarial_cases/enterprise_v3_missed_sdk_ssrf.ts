type PartnerGateway = {
  sendWebhook: (options: { endpoint: string; payload: unknown; timeoutMs: number }) => Promise<unknown>;
};

export async function emitPayrollWebhook(task: any, partnerGateway: PartnerGateway) {
  const callbackEndpoint = task.partnerConfig.callbackEndpoint;
  return partnerGateway.sendWebhook({
    endpoint: callbackEndpoint,
    payload: {
      payrollId: task.payrollId,
      tenantId: task.tenantId,
      status: task.status,
    },
    timeoutMs: 1500,
  });
}
