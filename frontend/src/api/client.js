import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';

class ApiClient {
  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000,
    });

    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response) {
          const message = error.response.data?.detail || error.message;
          return Promise.reject(new Error(message));
        }
        return Promise.reject(new Error(error.message || 'Network error'));
      }
    );
  }

  // Health
  async health() {
    const response = await this.client.get('/health');
    return response.data;
  }

  // Dataset
  async generateDataset(size = 300, seed) {
    const response = await this.client.post('/dataset/generate', { size, seed });
    return response.data;
  }

  async loadDataset() {
    const response = await this.client.post('/dataset/load');
    return response.data;
  }

  async resetDataset() {
    const response = await this.client.post('/dataset/reset');
    return response.data;
  }

  async getDatasetStats() {
    const response = await this.client.get('/dataset/stats');
    return response.data;
  }

  // Cases
  async listCases(params) {
    const response = await this.client.get('/cases', { params });
    return response.data;
  }

  async getCase(caseId) {
    const response = await this.client.get(`/cases/${caseId}`);
    return response.data;
  }

  async getCaseAgents(caseId) {
    const response = await this.client.get(`/cases/${caseId}/agents`);
    return response.data;
  }

  async getCaseDiagnosis(caseId) {
    const response = await this.client.get(`/cases/${caseId}/diagnosis`);
    return response.data;
  }

  async getCasePolicy(caseId) {
    const response = await this.client.get(`/cases/${caseId}/policy`);
    return response.data;
  }

  async getCaseQuorum(caseId) {
    const response = await this.client.get(`/cases/${caseId}/quorum`);
    return response.data;
  }

  async getCaseSaga(caseId) {
    const response = await this.client.get(`/cases/${caseId}/saga`);
    return response.data;
  }

  async getCaseEvents(caseId) {
    const response = await this.client.get(`/cases/${caseId}/events`);
    return response.data;
  }

  async getCaseOutcome(caseId) {
    const response = await this.client.get(`/cases/${caseId}/outcome`);
    return response.data;
  }

  async diagnoseCase(caseId, correlationId) {
    const response = await this.client.post(`/cases/${caseId}/diagnose`, { correlation_id: correlationId });
    return response.data;
  }

  async recoverCase(caseId, correlationId) {
    const response = await this.client.post(`/cases/${caseId}/recover`, { correlation_id: correlationId });
    return response.data;
  }

  // Batch
  async runBatch(request) {
    const response = await this.client.post('/batch/run', request);
    return response.data;
  }

  async getBatchStatus(runId) {
    const response = await this.client.get(`/batch/${runId}`);
    return response.data;
  }

  async getBatchCases(runId, skip = 0, limit = 50) {
    const response = await this.client.get(`/batch/${runId}/cases`, { params: { skip, limit } });
    return response.data;
  }

  // Quorum
  async runQuorumScenario(caseId, scenario, actions) {
    const response = await this.client.post('/quorum/scenario', { case_id: caseId, scenario, actions });
    return response.data;
  }

  // Metrics
  async getMetrics() {
    const response = await this.client.get('/metrics');
    return response.data;
  }

  async getMetricsSummary() {
    const response = await this.client.get('/metrics/summary');
    return response.data;
  }

  async getDashboardMetrics() {
    const response = await this.client.get('/metrics/dashboard');
    return response.data;
  }

  // Dashboard
  async getDashboardOverview() {
    const response = await this.client.get('/dashboard/overview');
    return response.data;
  }

  async getHumanReviewQueue(skip = 0, limit = 50) {
    const response = await this.client.get('/dashboard/human-review', { params: { skip, limit } });
    return response.data;
  }
}

export const apiClient = new ApiClient();
export default apiClient;