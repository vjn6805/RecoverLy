import apiClient from './client';

export const batchApi = {
  run: (request) => apiClient.runBatch(request),

  getStatus: (runId) => apiClient.getBatchStatus(runId),

  getCases: (runId, skip = 0, limit = 50) => apiClient.getBatchCases(runId, skip, limit),
};