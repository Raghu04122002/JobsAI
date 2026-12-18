'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, ExternalLink, FileText, Check } from 'lucide-react'

import {
  getMuseRun, getMuseRuns, MuseRunDetail, MuseRunSummary, openMuseResumePdf, setMuseBlockedStatus,
} from '@/lib/api'

const EMAIL_LABEL: Record<string, string> = {
  interview: 'Interview invite',
  recruiter_reply: 'Recruiter reply',
  assessment: 'Assessment',
  rejection: 'Rejection',
  confirmation: 'Confirmation',
}
const EMAIL_ORDER = ['interview', 'assessment', 'recruiter_reply', 'rejection', 'confirmation']

function formatDate(iso: string) {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
}

function deadlineText(iso: string | null) {
  if (!iso) return null
  const d = new Date(iso)
  const days = Math.ceil((d.getTime() - Date.now()) / 86_400_000)
  const when = d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
  if (days < 0) return `Due ${when} (passed)`
  if (days === 0) return `Due today, ${when}`
  return `Due ${when} (${days}d left)`
}

export function MuseReport({ onChange }: { onChange?: () => void }) {
  const [runs, setRuns] = useState<MuseRunSummary[]>([])
  const [index, setIndex] = useState(0) // 0 = newest run
  const [detail, setDetail] = useState<MuseRunDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    getMuseRuns()
      .then(r => setRuns(r.data))
      .catch(() => setError('Could not load Muse reports.'))
      .finally(() => setLoading(false))
  }, [])

  const runDate = runs[index]?.run_date
  const loadDetail = useCallback(async () => {
    if (!runDate) return
    try {
      const r = await getMuseRun(runDate)
      setDetail(r.data)
    } catch {
      setError('Could not load this report.')
    }
  }, [runDate])

  useEffect(() => { loadDetail() }, [loadDetail])

  const emails = useMemo(() => {
    const list = detail?.email_updates || []
    return [...list].sort((a, b) => EMAIL_ORDER.indexOf(a.kind) - EMAIL_ORDER.indexOf(b.kind))
  }, [detail])

  const resolveBlocked = async (id: number) => {
    await setMuseBlockedStatus(id, 'resolved')
    await loadDetail()
    onChange?.()
  }

  if (loading) return <div className="panel"><p className="muse-muted">Loading Muse report…</p></div>
  if (error && !detail) return <div className="panel"><p className="muse-muted">{error}</p></div>
  if (runs.length === 0) {
    return (
      <div className="panel">
        <h2>Muse Daily Report</h2>
        <p className="muse-muted">No reports yet. Muse&apos;s first daily run will show up here.</p>
      </div>
    )
  }

  const run = detail?.run
  return (
    <section className="muse-section">
      <div className="page-header" style={{ marginBottom: 24 }}>
        <h2 className="chart-title">Muse Daily Report</h2>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <button className="muse-nav" onClick={() => setIndex(i => Math.min(i + 1, runs.length - 1))}
            disabled={index >= runs.length - 1} aria-label="Older report">
            <ChevronLeft size={18} />
          </button>
          <span className="chart-period">{runDate ? formatDate(runDate) : ''}</span>
          <button className="muse-nav" onClick={() => setIndex(i => Math.max(i - 1, 0))}
            disabled={index === 0} aria-label="Newer report">
            <ChevronRight size={18} />
          </button>
        </div>
      </div>

      {/* Headline numbers */}
      <div className="metrics-row">
        <div className="metric-card hero">
          <span className="metric-label">Applied today</span>
          <div className="metric-value">{run?.applied_today ?? '—'}</div>
        </div>
        <div className="metric-card">
          <span className="metric-label">Total submitted</span>
          <div className="metric-value">{run?.total_submitted ?? '—'}</div>
        </div>
        <div className="metric-card">
          <span className="metric-label">Total rejected</span>
          <div className="metric-value">{run?.total_rejected ?? '—'}</div>
        </div>
        <div className="metric-card">
          <span className="metric-label">Open assessments</span>
          <div className="metric-value">{run?.open_assessments ?? '—'}</div>
        </div>
      </div>

      <div className="muse-grid">
        {/* Gmail updates */}
        <div className="panel muse-panel">
          <h2>Gmail Updates</h2>
          {emails.length === 0 ? <p className="muse-muted">No new emails in this run.</p> : (
            <div className="muse-cards">
              {emails.map(e => (
                <div key={e.id} className={`muse-card kind-${e.kind}`}>
                  <span className="muse-tag">{EMAIL_LABEL[e.kind] || e.kind}</span>
                  <p className="muse-card-title">{e.company}{e.role ? ` · ${e.role}` : ''}</p>
                  {e.subject && <p className="muse-card-sub">{e.subject}</p>}
                  {e.summary && <p className="muse-card-body">{e.summary}</p>}
                  {e.deadline && <p className="muse-deadline">{deadlineText(e.deadline)}</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Needs you */}
        <div className="panel muse-panel">
          <h2>Not Applied: Needs You</h2>
          {(detail?.blocked.length ?? 0) === 0 ? <p className="muse-muted">Nothing blocked right now.</p> : (
            <div className="muse-cards">
              {detail!.blocked.map(b => (
                <div key={b.id} className="muse-card kind-blocked">
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                    <p className="muse-card-title">{b.company} · {b.role}</p>
                    {b.job_link && (
                      <a href={b.job_link} target="_blank" rel="noopener noreferrer" className="muse-link" aria-label="Open job">
                        <ExternalLink size={14} />
                      </a>
                    )}
                  </div>
                  {b.reason && <p className="muse-card-sub">{b.reason}</p>}
                  {b.action_needed && <p className="muse-card-body"><strong>Your step:</strong> {b.action_needed}</p>}
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 8 }}>
                    <span className="muse-muted" style={{ fontSize: 12 }}>
                      Tried {b.attempts}× · since {formatDate(b.first_seen)}
                    </span>
                    <button className="btn-secondary" style={{ fontSize: 12, padding: '6px 12px', gap: 6 }}
                      onClick={() => resolveBlocked(b.id)}>
                      <Check size={12} /> Done
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
          {(detail?.skipped.length ?? 0) > 0 && (
            <>
              <h3 className="muse-h3">Other skips</h3>
              <ul className="muse-skips">
                {detail!.skipped.map(s => (
                  <li key={s.reason} title={s.examples?.join('\n')}>
                    <span>{s.reason}</span><span className="muse-count">{s.count}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        {/* Skill gaps */}
        <div className="panel muse-panel">
          <h2>Skill Gaps</h2>
          {(detail?.skill_gaps.length ?? 0) === 0 ? <p className="muse-muted">No skill gaps reported.</p> : (
            <ul className="muse-gaps">
              {detail!.skill_gaps.map(g => (
                <li key={g.skill}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span className="muse-card-title">{g.skill}</span>
                    <span className="muse-count">{g.mentions} jobs</span>
                  </div>
                  {g.suggestion && <p className="muse-card-body">{g.suggestion}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Resume examples */}
        <div className="panel muse-panel">
          <h2>Resume Examples</h2>
          {(detail?.resume_examples.length ?? 0) === 0 ? <p className="muse-muted">No resumes attached to this run.</p> : (
            <div className="muse-cards">
              {detail!.resume_examples.map(r => (
                <button key={r.id} className="muse-card muse-resume" onClick={() => openMuseResumePdf(r.id)}>
                  <FileText size={18} />
                  <div style={{ textAlign: 'left' }}>
                    <p className="muse-card-title">{r.company || r.filename}</p>
                    <p className="muse-card-sub">{r.role || r.filename}</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Applications that day */}
      <div className="panel">
        <h2>Applied This Run ({detail?.applications.length ?? 0})</h2>
        {(detail?.applications.length ?? 0) === 0 ? <p className="muse-muted">No applications in this run.</p> : (
          <div className="muse-app-grid">
            {detail!.applications.map(a => (
              <div key={a.id} className="muse-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                  <p className="muse-card-title">{a.company}</p>
                  {a.job_link && (
                    <a href={a.job_link} target="_blank" rel="noopener noreferrer" className="muse-link" aria-label="Open job">
                      <ExternalLink size={14} />
                    </a>
                  )}
                </div>
                <p className="muse-card-sub">{a.role}</p>
                <p className="muse-card-body">
                  {[a.location, a.salary].filter(Boolean).join(' · ') || '—'}
                </p>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
                  {a.role_type && <span className="muse-tag">{a.role_type}</span>}
                  {a.status !== 'APPLIED' && <span className="muse-tag dark">{a.status.toLowerCase()}</span>}
                </div>
                {a.confirmation && <p className="muse-confirm">✓ {a.confirmation}</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
