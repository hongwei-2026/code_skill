type HttpClient = { get: (url: string) => Promise<unknown> };

export async function pullVendorReport(task: any, client: HttpClient) {
  const host = task.vendorHost;
  const path = task.reportPath;
  const url = `https://${host}${path}`;
  return client.get(url);
}
