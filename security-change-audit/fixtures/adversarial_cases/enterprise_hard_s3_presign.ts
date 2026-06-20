type StorageClient = {
  createSignedUrl: (bucket: string, key: string, expiresInSeconds: number) => Promise<string>;
};

const TENANT_BUCKET = "tenant-private-files";

export async function getExportDownloadUrl(req: any, res: any, storageClient: StorageClient) {
  const objectKey = `${req.user.tenantId}/${req.query.objectKey}`;
  const signedUrl = await storageClient.createSignedUrl(TENANT_BUCKET, objectKey, 900);
  return res.json({ downloadUrl: signedUrl });
}
