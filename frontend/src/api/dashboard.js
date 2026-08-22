import apiClient from './client';

export const dashboardApi = {
  getOverview: () => apiClient.getDashboardOverview(),
  getHumanReviewQueue: (skip = 0, limit = 50) => apiClient.getHumanReviewQueue(skip, limit),
};