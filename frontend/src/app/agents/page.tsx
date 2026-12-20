'use client'

import { FormEvent, useEffect, useState } from 'react'

import { Sidebar } from '@/components/Sidebar'
import { PageHeader } from '@/components/PageHeader'
import {
  AgentKeyInfo, AgentReportInfo, createAgentKey, getAgentKeys, getAgentReports, revokeAgentKey,
} from '@/lib/api'
import { API_BASE_URL } from '@/lib/config'

const EXAMPLE = `{
  "agent": "My GPT agent",
  "applications": [
    {
      "company": "Acme Corp",
      "role": "Backend Engineer",
      "status": "applied",
      "applied_date": "2026-12-20",
      "job_url": "https://acme.com/careers/123",
      "location": "Chicago, IL",
      "salary": "$110k-$130k",
      "match_score": 82,
      "job_description": "Full text of the job posting...",
      "company_details": {
        "website": "https://acme.com",
        "careers_url": "https://acme.com/careers",
        "linkedin_url": "https://www.linkedin.com/company/acme",
        "logo_url": "https://acme.com/logo.png",
        "industry": "Robotics",
        "size": "201-500 employees",
        "headquarters": "Chicago, IL",
        "founded": "2012",
        "description": "What the company does, in a few sentences."
      }
    }
  ]
}`

const PROMPT = `After each run, send a JSON report of every job you applied to to JobAI:
POST ${'{API_URL}'}/api/v1/agent-reports/
Header: Authorization: Bearer {YOUR_KEY}
For each application include: company, role, status (applied, assessment, interview, rejected or offer),
applied_date (YYYY-MM-DD), job_url, location, salary, match_score (0-100),
job_description (the full posting text), and company_details
(website, careers_url, linkedin_url, logo_url, industry, size, headquarters, founded, description).
Send at most 200 applications per request. Sending the same job again updates it instead of duplicating it.`

function when(ts: string | null) {
  return ts ? new Date(ts).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '—'
}

export default function AgentsPage() {
  const [keys, setKeys] = useState<AgentKeyInfo[]>([])
  const [reports, setReports] = useState<AgentReportInfo[]>([])
  const [name, setName] = useState('')
  const [newKey, setNewKey] = useState<AgentKeyInfo | null>(null)
  const [copied, setCopied] = useState('')
  const [error, setError] = useState('')

  const load = () => {
    getAgentKeys().then(r => setKeys(r.data)).catch(() => setError('Could not load your agents.'))
    getAgentReports().then(r => setReports(r.data)).catch(() => setReports([]))
  }
  useEffect(load, [])

  const create = async (e: FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    setError('')
    try {
      const r = await createAgentKey(name.trim())
      setNewKey(r.data)
      setName('')
      load()
    } catch { setError('Could not create the key.') }
  }

  const revoke = async (k: AgentKeyInfo) => {
    if (!confirm(`Disconnect "${k.name}"? Its key stops working right away.`)) return
    try { await revokeAgentKey(k.id); load() } catch { setError('Could not disconnect it.') }
  }

  const copy = async (label: string, text: string) => {
    try { await navigator.clipboard.writeText(text); setCopied(label); setTimeout(() => setCopied(''), 2000) }
    catch { setCopied('') }
  }

  const endpoint = `${API_BASE_URL}/api/v1/agent-reports/`
  const curl = `curl -X POST ${endpoint} \\\n  -H "Authorization: Bearer ${newKey?.key ?? 'jai_YOUR_KEY'}" \\\n  -H "Content-Type: application/json" \\\n  -d @report.json`

  return (
    <div className="app-shell">
      <Sidebar />
      <main className="main-content">
        <PageHeader title="AI agents" subtitle="Connect any AI that applies to jobs for you. It reports each application, with the company details and job description, to your dashboard." />
        <div className="ov">
          {error && <div className="ov-card" style={{ color: '#B42318' }}>{error}</div>}

          <div className="ov-row">
            <form className="ov-card" style={{ flex: '1 1 340px', display: 'flex', flexDirection: 'column', gap: 12 }} onSubmit={create}>
              <h2>1. Create a key</h2>
              <label htmlFor="agent-name" style={{ fontSize: 13, fontWeight: 600 }}>Agent name (shown as the source on your board)</label>
              <input id="agent-name" className="input" placeholder="e.g. My GPT agent" value={name} maxLength={120}
                onChange={e => setName(e.target.value)} />
              <button className="btn-primary" type="submit" disabled={!name.trim()}>Create key</button>
              {newKey?.key && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 12, border: '1px solid #F5C2BE', background: '#FFF5F4', borderRadius: 8 }}>
                  <strong style={{ fontSize: 13 }}>Copy this key now. It won&apos;t be shown again.</strong>
                  <code style={{ fontSize: 13, wordBreak: 'break-all' }}>{newKey.key}</code>
                  <button type="button" className="btn btn-secondary" onClick={() => copy('key', newKey.key!)}>
                    {copied === 'key' ? 'Copied' : 'Copy key'}
                  </button>
                </div>
              )}
            </form>

            <div className="ov-card" style={{ flex: '1 1 340px', display: 'flex', flexDirection: 'column', gap: 10 }}>
              <h2>Connected agents</h2>
              {keys.length === 0 && <p className="ov-empty">None yet.</p>}
              {keys.map(k => (
                <div key={k.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'center', padding: 12, border: '1px solid #EEEEEE', borderRadius: 8 }}>
                  <div>
                    <strong style={{ fontSize: 14 }}>{k.name}</strong>
                    <div style={{ fontSize: 12, color: '#666', marginTop: 2 }}>
                      Key …{k.last_four} · {k.reports} reports · last {when(k.last_report_at)}
                    </div>
                  </div>
                  <button className="btn btn-danger" onClick={() => revoke(k)}>Disconnect</button>
                </div>
              ))}
            </div>
          </div>

          <div className="ov-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <h2>2. Tell your agent how to report</h2>
            <p style={{ margin: 0, fontSize: 14, color: '#444' }}>
              Paste this into your agent&apos;s instructions, with your key and this endpoint: <code>{endpoint}</code>
            </p>
            <div className="code-block">{PROMPT.replace('{API_URL}', API_BASE_URL)}</div>
            <button className="btn btn-secondary" style={{ alignSelf: 'flex-start' }}
              onClick={() => copy('prompt', PROMPT.replace('{API_URL}', API_BASE_URL))}>
              {copied === 'prompt' ? 'Copied' : 'Copy instructions'}
            </button>
            <h3 style={{ margin: '8px 0 0', fontSize: 15 }}>Report format</h3>
            <p style={{ margin: 0, fontSize: 13, color: '#666' }}>Only company and role are required. Everything in company_details fills the company page.</p>
            <div className="code-block">{EXAMPLE}</div>
            <h3 style={{ margin: '8px 0 0', fontSize: 15 }}>Test it from a terminal</h3>
            <div className="code-block">{curl}</div>
          </div>

          <div className="ov-card">
            <h2>Recent reports</h2>
            {reports.length === 0 && <p className="ov-empty">No reports received yet.</p>}
            {reports.length > 0 && (
              <table className="data-table" style={{ marginTop: 10 }}>
                <thead><tr><th>Agent</th><th>Received</th><th>New</th><th>Updated</th><th>Companies</th></tr></thead>
                <tbody>
                  {reports.map(r => (
                    <tr key={r.id}>
                      <td>{r.agent_name}</td><td>{when(r.received_at)}</td>
                      <td>{r.applications_created}</td><td>{r.applications_updated}</td><td>{r.companies_touched}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
