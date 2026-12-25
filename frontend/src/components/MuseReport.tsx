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
  const [tab, setTab] = useState<'needs' | 'gmail' | 'applied' | 'skills' | 'resumes'>('needs')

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
  const firstRun = runs[runs.length - 1]?.run_date
  const blockedOpen = (detail?.blocked || []).filter(b => b.status === 'open')
  const tabs = [
    { key: 'needs' as const, label: 'Needs you', n: blockedOpen.length },
    { key: 'gmail' as const, label: 'Gmail', n: emails.length },
    { key: 'applied' as const, label: 'Applied', n: detail?.applications.length ?? 0 },
    { key: 'skills' as const, label: 'Skill gaps', n: detail?.skill_gaps.length ?? 0 },
    { key: 'resumes' as const, label: 'Resumes', n: detail?.resume_examples.length ?? 0 },
  ]

  return (
    <section className="ov-card muse-compact" aria-label="Muse daily report">
      <div className="ov-detail-head">
        <div>
          <h2>Muse daily report</h2>
          <p className="muse-muted" style={{ margin: '4px 0 0', fontSize: 13 }}>
            {run ? <>Applied <strong>{run.applied_today}</strong> this run. Muse&apos;s own lifetime count: {run.total_submitted} submitted, {run.total_rejected} rejected
              {firstRun && <> (JobAI has tracked from {formatDate(firstRun)})</>}.</> : '…'}
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <button className="ov-icon-btn" onClick={() => setIndex(i => Math.min(i + 1, runs.length - 1))}
            disabled={index >= runs.length - 1} aria-label="Older report"><ChevronLeft size={16} /></button>
          <span style={{ fontSize: 13, fontWeight: 600, minWidth: 92, textAlign: 'center' }}>{runDate ? formatDate(runDate) : ''}</span>
          <button className="ov-icon-btn" onClick={() => setIndex(i => Math.max(i - 1, 0))}
            disabled={index === 0} aria-label="Newer report"><ChevronRight size={16} /></button>
        </div>
      </div>

      <div className="muse-tabs" role="tablist" aria-label="Muse report sections">
        {tabs.map(t => (
          <button key={t.key} role="tab" aria-selected={tab === t.key} className={tab === t.key ? 'on' : ''}
            onClick={() => setTab(t.key)}>
            {t.label}{t.n > 0 && <span className="muse-tab-n">{t.n}</span>}
          </button>
        ))}
      </div>

      <div role="tabpanel" className="muse-tabpanel">
        {tab === 'needs' && (blockedOpen.length === 0 ? <p className="muse-muted">Nothing needs you right now.</p> : (
          <ul className="muse-list">
            {blockedOpen.map(b => (
              <li key={b.id}>
                <div style={{ minWidth: 0 }}>
                  <strong>{b.company}</strong> · {b.role}
                  {b.action_needed && <div className="muse-sub"><strong>Your step:</strong> {b.action_needed}</div>}
                  <div className="muse-sub">{b.reason}{b.reason ? ' · ' : ''}tried {b.attempts}×</div>
                </div>
                <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                  {b.job_link && <a href={b.job_link} target="_blank" rel="noopener noreferrer" className="ov-icon-btn" aria-label={`Open ${b.company} job`}><ExternalLink size={14} /></a>}
                  <button className="ov-pill" onClick={() => resolveBlocked(b.id)}><Check size={12} /> Done</button>
                </div>
              </li>
            ))}
          </ul>
        ))}

        {tab === 'gmail' && (emails.length === 0 ? <p className="muse-muted">No new emails in this run.</p> : (
          <ul className="muse-list">
            {emails.map(e => (
              <li key={e.id}>
                <div style={{ minWidth: 0 }}>
                  <strong>{e.company}</strong>{e.role ? ` · ${e.role}` : ''}
                  {e.subject && <div className="muse-sub">{e.subject}</div>}
                  {e.deadline && <div className="muse-sub" style={{ color: '#B42318' }}>{deadlineText(e.deadline)}</div>}
                </div>
                <span className={`ov-status kind-${e.kind}`}>{EMAIL_LABEL[e.kind] || e.kind}</span>
              </li>
            ))}
          </ul>
        ))}

        {tab === 'applied' && ((detail?.applications.length ?? 0) === 0 ? <p className="muse-muted">No applications in this run.</p> : (
          <ul className="muse-list">
            {detail!.applications.map(a => (
              <li key={a.id}>
                <div style={{ minWidth: 0 }}>
                  <strong>{a.company}</strong> · {a.role}
                  <div className="muse-sub">{[a.location, a.salary].filter(Boolean).join(' · ') || '—'}</div>
                </div>
                {a.job_link && <a href={a.job_link} target="_blank" rel="noopener noreferrer" className="ov-icon-btn" aria-label={`Open ${a.company} job`}><ExternalLink size={14} /></a>}
              </li>
            ))}
          </ul>
        ))}

        {tab === 'skills' && ((detail?.skill_gaps.length ?? 0) === 0 ? <p className="muse-muted">No skill gaps reported.</p> : (
          <ul className="muse-list">
            {detail!.skill_gaps.map(g => (
              <li key={g.skill}>
                <div style={{ minWidth: 0 }}>
                  <strong>{g.skill}</strong>
                  {g.suggestion && <div className="muse-sub">{g.suggestion}</div>}
                </div>
                <span className="muse-count">{g.mentions} jobs</span>
              </li>
            ))}
          </ul>
        ))}

        {tab === 'resumes' && ((detail?.resume_examples.length ?? 0) === 0 ? <p className="muse-muted">No resumes attached to this run.</p> : (
          <ul className="muse-list">
            {detail!.resume_examples.map(r => (
              <li key={r.id}>
                <div style={{ minWidth: 0 }}><strong>{r.company || r.filename}</strong>{r.role ? ` · ${r.role}` : ''}</div>
                <button className="ov-pill" onClick={() => openMuseResumePdf(r.id)}><FileText size={12} /> Open PDF</button>
              </li>
            ))}
          </ul>
        ))}
      </div>
    </section>
  )
}
