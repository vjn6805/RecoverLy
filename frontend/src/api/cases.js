import apiClient from './client';

export const casesApi = {
  list: (params) => apiClient.listCases(params),

  get: (caseId) => apiClient.getCase(caseId),

  getAgents: (caseId) => apiClient.getCaseAgents(caseId),

  getDiagnosis: (caseId) => apiClient.getCaseDiagnosis(caseId),

  getPolicy: (caseId) => apiClient.getCasePolicy(caseId),

  getQuorum: (caseId) => apiClient.getCaseQuorum(caseId),

  getSaga: (caseId) => apiClient.getCaseSaga(caseId),

  getEvents: (caseId) => apiClient.getCaseEvents(caseId),

  getOutcome: (caseId) => apiClient.getCaseOutcome(caseId),

  diagnose: (caseId, correlationId) => apiClient.diagnoseCase(caseId, correlationId),

  recover: (caseId, correlationId) => apiClient.recoverCase(caseId, correlationId),
};