type MeshClient = {
  post: (serviceUrl: string, body: unknown, options: { timeout: number; headers: Record<string, string> }) => Promise<unknown>;
};

export async function deliverWorkflowResult(event: any, meshClient: MeshClient) {
  const serviceUrl = event.meta.callbackServiceUrl;
  return meshClient.post(
    serviceUrl,
    {
      workflowId: event.workflowId,
      result: event.result,
      actor: event.actor,
    },
    {
      timeout: 2000,
      headers: { "x-tenant-id": event.tenantId },
    }
  );
}
