'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'

import { Sidebar } from '@/components/Sidebar'
import { PageHeader } from '@/components/PageHeader'
import { CompanySummary, searchCompanies } from '@/lib/api'

export default function CompaniesPage() {
  const [query, setQuery] = useState('')
  const [rows, setRows] = useState<CompanySummary[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const t = setTimeout(() => {
      setLoading(true)
      searchCompanies(query.trim())
        .then(r => setRows(r.data.results || []))
        .catch(() => setRows([]))
        .finally(() => setLoading(false))
    }, 250)
    return () => clearTimeout(t)
  }, [query])

  return (
    <div className="app-shell">
      <Sidebar />
      <main className="main-content">
        <PageHeader title="Companies" subtitle="Every company you've applied to. Open one to see its details and job descriptions." />
        <div className="ov">
          <div className="ov-search">
            <label htmlFor="co-q" style={{ position: 'absolute', left: -9999 }}>Search companies</label>
            <input id="co-q" type="search" placeholder="Search by name or industry" value={query} onChange={e => setQuery(e.target.value)} />
          </div>
          <div className="ov-card" style={{ padding: 0, overflow: 'hidden' }}>
            <table className="data-table">
              <thead><tr><th>Company</th><th>Industry</th><th>Headquarters</th><th>Applications</th><th>Last applied</th></tr></thead>
              <tbody>
                {rows.map(c => (
                  <tr key={c.id}>
                    <td><Link href={`/companies/${c.id}`} style={{ fontWeight: 600, color: '#0A0A0A' }}>{c.name}</Link></td>
                    <td>{c.industry || '—'}</td>
                    <td>{c.headquarters || '—'}</td>
                    <td>{c.application_count}</td>
                    <td>{c.last_applied || '—'}</td>
                  </tr>
                ))}
                {!loading && rows.length === 0 && (
                  <tr><td colSpan={5} style={{ textAlign: 'center', color: '#999', padding: '40px 24px' }}>
                    {query ? 'No companies match.' : 'No companies yet. They appear as you add applications.'}
                  </td></tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="ov-empty">Showing up to 20. Search to find others.</p>
        </div>
      </main>
    </div>
  )
}
