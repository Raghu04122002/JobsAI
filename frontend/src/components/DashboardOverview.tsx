'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { ChevronLeft, ChevronRight } from 'lucide-react'

import {
  AgentKeyInfo, Application, AppStatus, CompanySummary, DailyStats,
  getAgentKeys, getApplications, getDailyStats, searchCompanies, setApplicationStatus,
} from '@/lib/api'

type Preset = 'today' | '7' | '30' | 'all' | 'day'

const STAGES: { status: AppStatus; label: string }[] = [
  { status: 'APPLIED', label: 'Applied' },
  { status: 'ASSESSMENT', label: 'Assessment' },
  { status: 'INTERVIEW', label: 'Interview' },
  { status: 'OFFER', label: 'Offer' },
  { status: 'REJECTED', label: 'Rejected' },
]
const SOURCES = [
  { key: 'ALL', label: 'All sources' },
  { key: 'MUSE', label: 'Muse' },
  { key: 'AGENT', label: 'AI agents' },
  { key: 'MANUAL', label: 'Manual' },
]
const CARDS_PER_COLUMN = 8

function iso(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
function addDays(isoDate: string, n: number) {
  const [y, m, d] = isoDate.split('-').map(Number)
  return iso(new Date(y, m - 1, d + n))
}
function pretty(isoDate: string, withWeekday = false) {
  const [y, m, d] = isoDate.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', ...(withWeekday ? { weekday: 'short' } : {}),
  })
}
function ago(isoDate: string, today: string) {
  const [y, m, d] = isoDate.split('-').map(Number)
  const [ty, tm, td] = today.split('-').map(Number)
  const days = Math.round((new Date(ty, tm - 1, td).getTime() - new Date(y, m - 1, d).getTime()) / 86400000)
  return days <= 0 ? 'today' : days === 1 ? 'yesterday' : `${days}d ago`
}

export function DashboardOverview({ refreshKey = 0 }: { refreshKey?: number }) {
  const today = iso(new Date())
  const [preset, setPreset] = useState<Preset>('30')
  const [day, setDay] = useState(today)
  const [source, setSource] = useState('ALL')
  const [query, setQuery] = useState('')
  const [apps, setApps] = useState<Application[]>([])
  const [stats, setStats] = useState<DailyStats | null>(null)
  const [companies, setCompanies] = useState<CompanySummary[]>([])
  const [showResults, setShowResults] = useState(false)
  const [agents, setAgents] = useState<AgentKeyInfo[]>([])
  const [done, setDone] = useState<Record<string, boolean>>({})
  const [loading, setLoading] = useState(true)
  const searchRef = useRef<HTMLDivElement>(null)

  // The date window the whole dashboard is filtered to.
  const range = useMemo(() => {
    if (preset === 'day') return { from: day, to: day, label: pretty(day, true) }
    if (preset === 'today') return { from: today, to: today, label: 'Today' }
    if (preset === 'all') return { from: '', to: '', label: 'All time' }
    const n = Number(preset)
    return { from: addDays(today, -(n - 1)), to: today, label: `Last ${n} days` }
  }, [preset, day, today])

  // The chart always shows a stretch of days; in single-day mode it shows the 30 days up to that day.
  const chartRange = useMemo(() => {
    if (preset === '7') return { from: addDays(today, -6), to: today }
    if (preset === 'all') return { from: addDays(today, -89), to: today }
    const end = preset === 'day' ? day : today
    return { from: addDays(end, -29), to: end }
  }, [preset, day, today])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    const params: Record<string, string> = {}
    if (range.from) params.date_from = range.from
    if (range.to) params.date_to = range.to
    getApplications(params)
      .then(r => { if (!cancelled) setApps(r.data.results || []) })
      .catch(err => console.error('Failed to load applications', err))
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [range.from, range.to, refreshKey])

  useEffect(() => {
    getDailyStats(chartRange.from, chartRange.to).then(r => setStats(r.data)).catch(() => setStats(null))
  }, [chartRange.from, chartRange.to, refreshKey])

  useEffect(() => {
    getAgentKeys().then(r => setAgents(r.data)).catch(() => setAgents([]))
    try { setDone(JSON.parse(localStorage.getItem('jobai-done-actions') || '{}')) } catch { /* ignore */ }
  }, [])

  // Company search (debounced)
  useEffect(() => {
    const q = query.trim()
    if (q.length < 2) { setCompanies([]); return }
    const t = setTimeout(() => {
      searchCompanies(q).then(r => setCompanies((r.data.results || []).slice(0, 6))).catch(() => setCompanies([]))
    }, 250)
    return () => clearTimeout(t)
  }, [query])

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) setShowResults(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return apps.filter(a =>
      (source === 'ALL' || a.source === source) &&
      (!q || `${a.company} ${a.role}`.toLowerCase().includes(q)))
  }, [apps, source, query])

  const count = (pred: (a: Application) => boolean) => visible.filter(pred).length
  const applied = visible.length
  const heardBack = count(a => a.status !== 'APPLIED')
  const interviews = count(a => a.status === 'INTERVIEW' || a.status === 'OFFER')
  const offers = count(a => a.status === 'OFFER')
  const pct = (n: number) => (applied ? Math.round((n / applied) * 100) : 0)

  const kpis = [
    { label: 'Applications', value: applied, note: range.label },
    { label: 'Response rate', value: applied ? `${pct(heardBack)}%` : '—', note: `${heardBack} heard back` },
    { label: 'Interviews', value: interviews, note: `${count(a => a.status === 'ASSESSMENT')} assessments open` },
    { label: 'Offers', value: offers, note: `${count(a => a.status === 'REJECTED')} rejected` },
  ]

  const move = async (app: Application, status: AppStatus) => {
    setApps(prev => prev.map(a => (a.id === app.id ? { ...a, status } : a)))
    try { await setApplicationStatus(app.id, status) }
    catch (err) {
      console.error('Failed to move application', err)
      setApps(prev => prev.map(a => (a.id === app.id ? { ...a, status: app.status } : a)))
    }
  }

  // Actions come from real applications: open assessments and upcoming interviews.
  const actions = visible
    .filter(a => a.status === 'ASSESSMENT' || a.status === 'INTERVIEW')
    .slice(0, 6)
    .map(a => ({
      id: `${a.id}-${a.status}`,
      title: a.status === 'ASSESSMENT' ? `Finish the ${a.company} assessment` : `Prep for the ${a.company} interview`,
      meta: a.role,
    }))
  const toggleDone = (id: string) => {
    const next = { ...done, [id]: !done[id] }
    setDone(next)
    try { localStorage.setItem('jobai-done-actions', JSON.stringify(next)) } catch { /* ignore */ }
  }

  const days = stats?.days ?? []
  const maxDay = Math.max(1, ...days.map(d => d.count))
  const pickDay = (d: string) => { setDay(d); setPreset('day') }

  return (
    <section className="ov" aria-label="Overview">
      <div className="ov-toolbar">
        <div className="ov-search" ref={searchRef}>
          <label htmlFor="ov-q" style={{ position: 'absolute', left: -9999 }}>Search companies and roles</label>
          <input
            id="ov-q" type="search" placeholder="Search a company or role" value={query} autoComplete="off"
            onChange={e => { setQuery(e.target.value); setShowResults(true) }}
            onFocus={() => setShowResults(true)}
          />
          {showResults && companies.length > 0 && (
            <div className="ov-results" role="listbox" aria-label="Companies">
              {companies.map(c => (
                <Link key={c.id} href={`/companies/${c.id}`} role="option" aria-selected={false}>
                  <span>
                    <strong>{c.name}</strong>
                    {(c.industry || c.headquarters) && <><br /><small>{[c.industry, c.headquarters].filter(Boolean).join(' · ')}</small></>}
                  </span>
                  <small>{c.application_count} {c.application_count === 1 ? 'application' : 'applications'}</small>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="ov-group">
          <div className="ov-seg" role="group" aria-label="Date range">
            {(['today', '7', '30', 'all'] as Preset[]).map(p => (
              <button key={p} className={preset === p ? 'on' : ''} onClick={() => setPreset(p)}>
                {p === 'today' ? 'Today' : p === 'all' ? 'All' : `${p} days`}
              </button>
            ))}
          </div>
          <button className="ov-icon-btn" aria-label="Previous day" onClick={() => pickDay(addDays(preset === 'day' ? day : today, -1))}>
            <ChevronLeft size={16} />
          </button>
          <label htmlFor="ov-day" style={{ position: 'absolute', left: -9999 }}>Pick a day</label>
          <input id="ov-day" className="ov-date" type="date" max={today} value={preset === 'day' ? day : ''}
            onChange={e => e.target.value && pickDay(e.target.value)} />
          <button className="ov-icon-btn" aria-label="Next day" disabled={preset !== 'day' || day >= today}
            onClick={() => pickDay(addDays(day, 1))}>
            <ChevronRight size={16} />
          </button>
        </div>
      </div>

      <div className="ov-kpis">
        {kpis.map(k => (
          <div className="ov-card" key={k.label}>
            <div className="ov-kpi-label">{k.label}</div>
            <div className="ov-kpi-value">{loading ? '…' : k.value}</div>
            <div className="ov-kpi-note">{k.note}</div>
          </div>
        ))}
      </div>

      <div className="ov-row">
        <div className="ov-card" style={{ flex: '2 1 460px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'baseline' }}>
            <h2>Applications per day</h2>
            <span style={{ fontSize: 13, color: '#666' }}>Click a day to see just that day</span>
          </div>
          <div className="ov-chart">
            {days.map(d => (
              <button key={d.date} title={`${pretty(d.date, true)}: ${d.count}`}
                aria-label={`${pretty(d.date, true)}, ${d.count} applications`}
                className={preset === 'day' && d.date === day ? 'on' : ''} onClick={() => pickDay(d.date)}>
                <span style={{ height: `${Math.max(2, (d.count / maxDay) * 100)}%`, opacity: d.count ? 1 : 0.25 }} />
              </button>
            ))}
          </div>
          {days.length > 0 && (
            <div className="ov-axis">
              <span>{pretty(days[0].date)}</span>
              <span>{pretty(days[Math.floor(days.length / 2)].date)}</span>
              <span>{days[days.length - 1].date === today ? 'Today' : pretty(days[days.length - 1].date)}</span>
            </div>
          )}
        </div>
        <div className="ov-card" style={{ flex: '1 1 280px' }}>
          <h2>Conversion funnel</h2>
          {[
            { label: 'Applied', n: applied, color: '#0A0A0A' },
            { label: 'Heard back', n: heardBack, color: '#555' },
            { label: 'Interview', n: interviews, color: '#888' },
            { label: 'Offer', n: offers, color: 'var(--red-primary)' },
          ].map(f => (
            <div className="ov-funnel-row" key={f.label}>
              <div><span>{f.label}</span><strong>{f.n}</strong></div>
              <div className="ov-track"><span style={{ width: `${f.n ? Math.max(3, pct(f.n)) : 0}%`, background: f.color }} /></div>
            </div>
          ))}
        </div>
      </div>

      <div className="ov-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
          <h2>Pipeline <span style={{ fontWeight: 400, fontSize: 14, color: '#666' }}>· {range.label}</span></h2>
          <div className="ov-pills" role="group" aria-label="Filter by source">
            {SOURCES.map(s => (
              <button key={s.key} className={`ov-pill ${source === s.key ? 'on' : ''}`} aria-pressed={source === s.key}
                onClick={() => setSource(s.key)}>{s.label}</button>
            ))}
          </div>
        </div>
        <div className="ov-board-wrap">
          <div className="ov-board">
            {STAGES.map((stage, i) => {
              const items = visible.filter(a => a.status === stage.status)
              return (
                <div className="ov-col" key={stage.status}>
                  <div className="ov-col-head"><span>{stage.label}</span><span style={{ color: '#666' }}>{items.length}</span></div>
                  {items.slice(0, CARDS_PER_COLUMN).map(a => (
                    <div className="ov-app" key={a.id}>
                      {a.company_id
                        ? <Link className="co" href={`/companies/${a.company_id}`}>{a.company}</Link>
                        : <strong style={{ fontSize: 14 }}>{a.company}</strong>}
                      <span className="role">{a.role}</span>
                      <div className="meta">
                        <span className={`ov-badge ${a.source}`}>{a.agent_name || (a.source === 'MUSE' ? 'Muse' : a.source === 'AGENT' ? 'AI agent' : 'Manual')}</span>
                        <span>{ago(a.applied_date, today)}</span>
                      </div>
                      <div className="ov-move">
                        {i > 0 && <button aria-label={`Move ${a.company} to ${STAGES[i - 1].label}`} onClick={() => move(a, STAGES[i - 1].status)}>←</button>}
                        {i < STAGES.length - 1 && <button aria-label={`Move ${a.company} to ${STAGES[i + 1].label}`} onClick={() => move(a, STAGES[i + 1].status)}>→</button>}
                      </div>
                    </div>
                  ))}
                  {items.length > CARDS_PER_COLUMN && (
                    <Link href="/applications" className="ov-more">+{items.length - CARDS_PER_COLUMN} more</Link>
                  )}
                  {items.length === 0 && <div className="ov-empty">Nothing here</div>}
                </div>
              )
            })}
          </div>
        </div>
      </div>

      <div className="ov-row">
        <div className="ov-card" style={{ flex: '1 1 340px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
            <h2>Next actions</h2>
            <span style={{ fontSize: 13, color: '#666' }}>{actions.filter(a => !done[a.id]).length} left</span>
          </div>
          {actions.length === 0 && <p className="ov-empty">No open assessments or interviews in this date range.</p>}
          {actions.map(t => (
            <label key={t.id} className={`ov-task ${done[t.id] ? 'done' : ''}`}>
              <input type="checkbox" checked={!!done[t.id]} onChange={() => toggleDone(t.id)} />
              <span style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>{t.title}</span>
                <span style={{ fontSize: 12, color: '#666' }}>{t.meta}</span>
              </span>
            </label>
          ))}
        </div>

        <div className="ov-dark" style={{ flex: '1 1 340px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <h2 style={{ margin: 0, fontFamily: 'var(--font-display)', fontSize: 18 }}>Your AI agents</h2>
            <Link href="/agents" className="ov-btn-red">Connect an AI agent</Link>
          </div>
          <p>Any AI tool that applies for you can report here with an API key. It sends each application with the company details and job description, and they show up on this board.</p>
          {agents.length === 0 && <p style={{ color: '#888' }}>No agents connected yet.</p>}
          {agents.slice(0, 4).map(g => (
            <div className="ov-agent" key={g.id}>
              <div>
                <strong style={{ fontSize: 14 }}>{g.name}</strong>
                <small>{g.last_report_at
                  ? `Last report ${new Date(g.last_report_at).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })} · ${g.applications_reported ?? 0} applications`
                  : 'No reports yet'}</small>
              </div>
              <span className="ov-status-ok">Connected</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
