'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { ArrowLeft, ExternalLink } from 'lucide-react'

import { Sidebar } from '@/components/Sidebar'
import { CompanyDetail, getCompany, updateCompany } from '@/lib/api'

const STATUS_LABEL: Record<string, string> = {
  APPLIED: 'Applied', ASSESSMENT: 'Assessment', INTERVIEW: 'Interview', OFFER: 'Offer', REJECTED: 'Rejected',
}
const EDITABLE: { key: keyof CompanyDetail; label: string; long?: boolean }[] = [
  { key: 'website', label: 'Website' },
  { key: 'careers_url', label: 'Careers page' },
  { key: 'linkedin_url', label: 'LinkedIn' },
  { key: 'industry', label: 'Industry' },
  { key: 'size', label: 'Size' },
  { key: 'headquarters', label: 'Headquarters' },
  { key: 'founded', label: 'Founded' },
  { key: 'description', label: 'About', long: true },
]

function host(url: string) {
  try { return new URL(url).hostname.replace(/^www\./, '') } catch { return url }
}

export default function CompanyPage() {
  const { id } = useParams<{ id: string }>()
  const [company, setCompany] = useState<CompanyDetail | null>(null)
  const [error, setError] = useState('')
  const [open, setOpen] = useState<number | null>(null)
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    getCompany(id)
      .then(r => { setCompany(r.data); setOpen(r.data.applications[0]?.id ?? null) })
      .catch(err => setError(err?.response?.status === 404 ? 'Company not found.' : 'Could not load this company.'))
  }, [id])

  const startEdit = () => {
    if (!company) return
    setForm(Object.fromEntries(EDITABLE.map(f => [f.key, String(company[f.key] ?? '')])))
    setEditing(true)
  }
  const save = async () => {
    if (!company) return
    setSaving(true)
    try {
      const r = await updateCompany(company.id, form as Partial<CompanyDetail>)
      setCompany(r.data)
      setEditing(false)
    } catch (err) {
      const data = (err as { response?: { data?: Record<string, string[]> } })?.response?.data
      setError(data ? Object.entries(data).map(([k, v]) => `${k}: ${v}`).join(' ') : 'Could not save.')
    } finally { setSaving(false) }
  }

  const facts = company ? [
    ['Industry', company.industry], ['Size', company.size], ['Headquarters', company.headquarters], ['Founded', company.founded],
  ].filter(([, v]) => v) : []

  return (
    <div className="app-shell">
      <Sidebar />
      <main className="main-content">
        <Link href="/companies" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 14, color: '#666', textDecoration: 'none', marginBottom: 20 }}>
          <ArrowLeft size={14} /> All companies
        </Link>

        {error && <div className="ov-card" style={{ color: '#B42318', marginBottom: 16 }}>{error}</div>}
        {!company && !error && <p className="ov-empty">Loading…</p>}

        {company && (
          <div className="ov">
            <div className="co-head">
              <div className="co-logo">
                {company.logo_url ? <img src={company.logo_url} alt="" /> : company.name.charAt(0).toUpperCase()}
              </div>
              <div style={{ flex: '1 1 300px' }}>
                <h1 className="page-title" style={{ margin: 0 }}>{company.name}</h1>
                <div style={{ fontSize: 14, color: '#666', marginTop: 4 }}>
                  {company.applications.length} {company.applications.length === 1 ? 'application' : 'applications'}
                  {company.applications[0] && ` · last applied ${company.applications[0].applied_date}`}
                </div>
              </div>
              {!editing && <button className="btn-secondary btn" onClick={startEdit}>Edit details</button>}
            </div>

            {editing ? (
              <div className="ov-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <h2>Edit company details</h2>
                {EDITABLE.map(f => (
                  <label key={f.key} style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13, fontWeight: 600 }}>
                    {f.label}
                    {f.long
                      ? <textarea className="input" rows={5} value={form[f.key] || ''} onChange={e => setForm({ ...form, [f.key]: e.target.value })} />
                      : <input className="input" value={form[f.key] || ''} onChange={e => setForm({ ...form, [f.key]: e.target.value })} />}
                  </label>
                ))}
                <div style={{ display: 'flex', gap: 10 }}>
                  <button className="btn-primary" onClick={save} disabled={saving}>{saving ? 'Saving…' : 'Save'}</button>
                  <button className="btn btn-secondary" onClick={() => setEditing(false)}>Cancel</button>
                </div>
              </div>
            ) : (
              <div className="ov-card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <h2>About</h2>
                {company.description
                  ? <p style={{ margin: 0, fontSize: 15, lineHeight: 1.6, color: '#333', whiteSpace: 'pre-wrap' }}>{company.description}</p>
                  : <p className="ov-empty" style={{ margin: 0 }}>No company details yet. Your AI agent adds them when it sends company_details, or you can add them with Edit details.</p>}
                {facts.length > 0 && (
                  <dl className="co-facts" style={{ margin: 0 }}>
                    {facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
                  </dl>
                )}
                <div className="co-links">
                  {company.website && <a href={company.website} target="_blank" rel="noopener noreferrer">{host(company.website)} <ExternalLink size={12} /></a>}
                  {company.careers_url && <a href={company.careers_url} target="_blank" rel="noopener noreferrer">Careers <ExternalLink size={12} /></a>}
                  {company.linkedin_url && <a href={company.linkedin_url} target="_blank" rel="noopener noreferrer">LinkedIn <ExternalLink size={12} /></a>}
                </div>
              </div>
            )}

            <div className="ov-card">
              <h2>Your applications here</h2>
              {company.applications.length === 0 && <p className="ov-empty">No applications.</p>}
              {company.applications.map(a => (
                <div key={a.id} style={{ borderTop: '1px solid #EEEEEE', paddingTop: 14, marginTop: 14 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'flex-start' }}>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 15 }}>{a.role}</div>
                      <div style={{ fontSize: 13, color: '#666', marginTop: 2 }}>
                        {[a.applied_date, a.location, a.salary].filter(Boolean).join(' · ')}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span className={`ov-badge ${a.source}`}>{a.agent_name || (a.source === 'MUSE' ? 'Muse' : a.source === 'AGENT' ? 'AI agent' : 'Manual')}</span>
                      <span className="status-badge outlined">{STATUS_LABEL[a.status] ?? a.status}</span>
                      {a.job_link && <a href={a.job_link} target="_blank" rel="noopener noreferrer" style={{ fontSize: 13, fontWeight: 600, color: '#0A0A0A' }}>Posting <ExternalLink size={12} /></a>}
                    </div>
                  </div>
                  {a.confirmation && <div className="muse-confirm">{a.confirmation}</div>}
                  {a.notes && <p style={{ fontSize: 13, color: '#444', margin: '8px 0 0' }}>{a.notes}</p>}
                  {a.job_description ? (
                    <>
                      <button className="btn btn-secondary" style={{ marginTop: 10 }} aria-expanded={open === a.id}
                        onClick={() => setOpen(open === a.id ? null : a.id)}>
                        {open === a.id ? 'Hide job description' : 'Show job description'}
                      </button>
                      {open === a.id && <div className="co-jd">{a.job_description}</div>}
                    </>
                  ) : <p className="ov-empty" style={{ margin: '8px 0 0' }}>No job description saved for this one.</p>}
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
