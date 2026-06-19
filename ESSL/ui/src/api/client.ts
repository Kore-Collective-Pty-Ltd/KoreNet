import axios, { AxiosInstance } from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const apiClient: AxiosInstance = axios.create({
  baseURL: API_URL,
  headers: { 'Content-Type': 'application/json' },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('essl_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('essl_token');
      window.location.href = '/';
    }
    return Promise.reject(error);
  },
);

export default apiClient;

export const graphClient = axios.create({
  baseURL: import.meta.env.VITE_GRAPH_URL || 'http://localhost:8001',
  headers: { 'Content-Type': 'application/json' },
});
graphClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('essl_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export const simClient = axios.create({
  baseURL: import.meta.env.VITE_SIM_URL || 'http://localhost:8003',
  headers: { 'Content-Type': 'application/json' },
});
simClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('essl_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export const scoreClient = axios.create({
  baseURL: import.meta.env.VITE_SCORE_URL || 'http://localhost:8004',
  headers: { 'Content-Type': 'application/json' },
});
scoreClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('essl_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
