import apiClient from './client';

export const metricsApi = {
  getAll: () => apiClient.getMetrics(),
  getSummary: () => apiClient.getMetricsSummary(),
  getDashboard: () => apiClient.getDashboardMetrics(),
};