import axios from 'axios';

/**
 * Dedicated Axios service layer for Paper Craft AI.
 *
 * By default requests target `/api`, which Vite proxies to http://127.0.0.1:8000
 * during local development. Set VITE_API_BASE_URL (for example in frontend/.env)
 * if the FastAPI backend is hosted at a different origin.
 */
const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '';

const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 45000,
});

/**
 * Extract a readable message from Axios errors (FastAPI validation, HTTP errors, network issues).
 */
export function extractErrorMessage(error, fallback = 'An unexpected error occurred.') {
  if (!error) return fallback;

  if (error.response) {
    const data = error.response.data;
    if (typeof data?.detail === 'string') {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      return data.detail
        .map((item) => {
          const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : '';
          return field ? `${field}: ${item.msg}` : item.msg;
        })
        .join(' | ');
    }
    if (typeof data?.message === 'string') {
      return data.message;
    }
    return `Server returned HTTP ${error.response.status}.`;
  }

  if (error.code === 'ECONNABORTED') {
    return 'Request timed out while waiting for the server. Please try again.';
  }

  if (error.request) {
    return 'Cannot reach the FastAPI backend. Confirm it is running on http://127.0.0.1:8000.';
  }

  return error.message || fallback;
}

export async function getHealth() {
  const { data } = await apiClient.get('/api/health');
  return data;
}

export async function getSubjectsAndUnits() {
  const { data } = await apiClient.get('/api/questions/subjects');
  return data;
}

export async function generateQuestionPaper(payload) {
  const { data } = await apiClient.post('/api/papers/generate', payload);
  return data;
}

export async function extractDocumentText(file) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post('/api/documents/extract', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function swapQuestion(payload) {
  const { data } = await apiClient.post('/api/questions/swap', payload);
  return data;
}

export async function approveQuestion(questionId) {
  const { data } = await apiClient.post(`/api/questions/${questionId}/approve`);
  return data;
}

export async function rejectQuestion(questionId) {
  const { data } = await apiClient.post(`/api/questions/${questionId}/reject`);
  return data;
}
