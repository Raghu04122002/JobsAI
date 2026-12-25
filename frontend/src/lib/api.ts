'use client'

import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios'
import { API_BASE_URL } from './config'
import { clearTokens, getAccessToken, getRefreshToken, setTokens } from './auth'

// Create axios instance
export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor to add auth token
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = getAccessToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// Response interceptor to handle token refresh
api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean }

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true

      try {
        const refreshToken = getRefreshToken()
        if (!refreshToken) {
          throw new Error('No refresh token available')
        }

        // Use axios directly to avoid interceptor loop
        const response = await axios.post(`${API_BASE_URL}/api/token/refresh/`, {
          refresh: refreshToken,
        })

        const { access } = response.data
        // Save new tokens
        setTokens(access, response.data.refresh || refreshToken)

        // Update authorization header
        if (originalRequest.headers) {
          originalRequest.headers.Authorization = `Bearer ${access}`
        }

        // Retry original request
        return api(originalRequest)
      } catch (refreshError) {
        // Refresh failed (token expired or invalid)
        clearTokens()
        // Optional: Redirect to login or handle session expiry
        if (typeof window !== 'undefined') {
          window.location.href = '/login'
        }
        return Promise.reject(refreshError)
      }
    }

    return Promise.reject(error)
  }
)
// ... existing code ...

export interface AnalysisResult {
  id: number
  match_score: number
  matched_keywords: string[]
  missing_keywords: string[]
  improvement_suggestions: string[]
  job_title: string
  company: string
  created_at: string
}

export const getAnalysisResults = () => api.get<{ results: AnalysisResult[] }>('/api/analysis-results/')
export const deleteAnalysisResult = (id: number) => api.delete(`/api/analysis-results/${id}/`)

// ---------- Application stats (counts across all pages) ----------

export interface ApplicationStats {
  total: number
  by_status: Record<string, number>
  week_start: string
  week_daily: number[]
}

export const getApplicationStats = (weekStart: string) =>
  api.get<ApplicationStats>('/api/applications/stats/', { params: { week_start: weekStart } })

// ---------- Muse daily report ----------

export interface MuseRunSummary {
  run_date: string
  applied_today: number
  total_submitted: number
  total_rejected: number
  open_assessments: number
  received_at: string
}

export interface MuseRunDetail {
  run: MuseRunSummary | null
  skipped: { reason: string; count: number; examples?: string[] }[]
  applications: {
    id: number; company: string; role: string; location: string; salary: string; role_type: string
    job_link: string; confirmation: string; status: string; applied_date: string
  }[]
  email_updates: {
    id: number; kind: string; company: string; role: string; subject: string; summary: string
    deadline: string | null; received_at: string | null
  }[]
  blocked: {
    id: number; company: string; role: string; job_link: string; reason: string; action_needed: string
    status: string; attempts: number; first_seen: string; last_seen: string
  }[]
  skill_gaps: { skill: string; mentions: number; suggestion: string; last_seen: string }[]
  resume_examples: { id: number; company: string; role: string; filename: string }[]
}

export const getMuseRuns = () => api.get<MuseRunSummary[]>('/api/muse/runs/')
export const getMuseRun = (runDate: string) => api.get<MuseRunDetail>(`/api/muse/runs/${runDate}/`)
export const setMuseBlockedStatus = (id: number, status: 'open' | 'resolved') =>
  api.patch(`/api/muse/blocked/${id}/`, { status })

// The PDF endpoint needs the JWT header, so fetch it as a blob and open that.
export const openMuseResumePdf = async (id: number) => {
  const win = window.open('', '_blank') // open now, before the await, so popup blockers allow it
  try {
    const res = await api.get(`/api/muse/resume-examples/${id}/pdf/`, { responseType: 'blob' })
    const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
    if (win) win.location.href = url
    else window.location.href = url
  } catch (err) {
    win?.close()
    console.error('Failed to open resume PDF', err)
  }
}

// Update MatchResponse type if it exists, or just ensure the call site handles it
// Ideally we should export the types from a shared file or here

// ---------- Applications (dashboard) ----------

export type AppStatus = 'APPLIED' | 'ASSESSMENT' | 'INTERVIEW' | 'OFFER' | 'REJECTED'

export interface Application {
  id: number
  company: string
  company_id: number | null
  role: string
  status: AppStatus
  applied_date: string
  match_score: number
  job_link: string
  location: string
  salary: string
  source: 'MANUAL' | 'MUSE' | 'AGENT'
  agent_name: string
  job_description: string
  updates?: { kind: string; subject: string; summary: string; received_at: string | null; deadline: string | null }[]
}

export const getApplications = (params: Record<string, string | number>) =>
  api.get<{ count: number; results: Application[] }>('/api/applications/', { params: { page_size: 1000, ...params } })

export const setApplicationStatus = (id: number, status: AppStatus) =>
  api.patch<Application>(`/api/applications/${id}/`, { status })

export interface DailyStats { days: { date: string; count: number }[]; total: number }

export const getDailyStats = (dateFrom: string, dateTo: string) =>
  api.get<DailyStats>('/api/applications/stats/', { params: { date_from: dateFrom, date_to: dateTo } })

// ---------- Companies ----------

export interface CompanySummary {
  id: number; name: string; industry: string; headquarters: string; logo_url: string; website: string
  application_count: number; last_applied: string | null
}

export interface CompanyDetail {
  id: number; name: string
  website: string; careers_url: string; linkedin_url: string; logo_url: string
  industry: string; size: string; headquarters: string; founded: string; description: string
  updated_at: string
  applications: (Omit<Application, 'company' | 'company_id'> & { confirmation: string; notes: string; role_type: string })[]
}

export const searchCompanies = (search: string) =>
  api.get<{ results: CompanySummary[] }>('/api/companies/', { params: { search } })
export const getCompany = (id: string | number) => api.get<CompanyDetail>(`/api/companies/${id}/`)
export const updateCompany = (id: number, data: Partial<CompanyDetail>) =>
  api.patch<CompanyDetail>(`/api/companies/${id}/`, data)

// ---------- AI agents ----------

export interface AgentKeyInfo {
  id: number; name: string; last_four: string; created_at: string; last_used_at: string | null
  reports: number; last_report_at: string | null; applications_reported: number | null
  key?: string // only in the create response
}

export interface AgentReportInfo {
  id: number; agent_name: string; received_at: string
  applications_created: number; applications_updated: number; companies_touched: number
}

export const getAgentKeys = () => api.get<AgentKeyInfo[]>('/api/agent-keys/')
export const createAgentKey = (name: string) => api.post<AgentKeyInfo>('/api/agent-keys/', { name })
export const revokeAgentKey = (id: number) => api.delete(`/api/agent-keys/${id}/`)
export const getAgentReports = () => api.get<AgentReportInfo[]>('/api/agent-reports/')
