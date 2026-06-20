type ApprovalService = {
  advanceNode: (requestId: string, approverId: string, reason?: string) => Promise<unknown>;
};

export async function fastTrackApproval(flowContext: any, approvalService: ApprovalService) {
  const requestId = flowContext.payload.requestId;
  const approverId = flowContext.payload.escalatedApproverId || flowContext.actor.userId;
  const reason = flowContext.payload.reason;
  return approvalService.advanceNode(requestId, approverId, reason);
}

export async function withdrawApproval(flowContext: any, approvalService: ApprovalService) {
  const requestId = flowContext.payload.requestId;
  const operatorId = flowContext.payload.operatorId || flowContext.actor.userId;
  return approvalService.advanceNode(requestId, operatorId, "withdraw");
}
