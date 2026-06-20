type IntegrationClient = {
  request: (options: { method: string; url: string; json: unknown; timeout: number }) => Promise<unknown>;
};

export async function deliverPartnerWebhook(job: any, integrationClient: IntegrationClient) {
  const callbackUrl = job.payload.callbackUrl.trim();
  return integrationClient.request({
    method: "POST",
    url: callbackUrl,
    json: {
      tenantId: job.tenantId,
      event: job.payload.event,
      data: job.payload.data,
    },
    timeout: 3000,
  });
}
