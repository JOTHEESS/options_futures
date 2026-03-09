import React from 'react'
import { fmt, interpClass } from '../utils/formatters.js'

export default function FuturesStrip({ futures }) {
  if (!futures?.length) {
    return (
      <div className='panel' style={styles.panel}>
        <div className='panel-title'>Futures Strip</div>
        <span style={{ color: 'var(--text-dim)', fontSize: 12 }}>Waiting for data…</span>
      </div>
    )
  }

  return (
    <div className='panel' style={styles.panel}>
      <div className='panel-title'>Futures Strip</div>
      <div style={styles.strip}>
        {futures.map(fut => (
          <FutCard key={fut.symbol} fut={fut} />
        ))}
      </div>
    </div>
  )
}

function FutCard({ fut }) {
  const isUp = fut.change_pct >= 0
  const icls = interpClass(fut.interpretation)

  return (
    <div style={styles.card}>
      {/* Symbol + badge */}
      <div style={styles.cardTop}>
        <span style={styles.sym}>{fut.name}</span>
        <span className={`badge ${icls}`} style={{ fontSize: 9, padding: '1px 5px' }}>
          {abbrev(fut.interpretation)}
        </span>
      </div>

      {/* LTP + change */}
      <div style={styles.ltp}>
        <span style={styles.ltpVal}>{fmt.price(fut.ltp)}</span>
        <span
          style={{
            ...styles.chg,
            color: isUp ? 'var(--green)' : 'var(--red)',
          }}
        >
          {isUp ? '▲' : '▼'} {Math.abs(fut.change_pct).toFixed(2)}%
        </span>
      </div>

      {/* OI + change OI */}
      <div style={styles.oiRow}>
        <div style={styles.oiItem}>
          <span style={styles.oiLabel}>OI</span>
          <span style={styles.oiVal}>{fmt.oi(fut.oi)}</span>
        </div>
        <div style={styles.oiItem}>
          <span style={styles.oiLabel}>ΔOI</span>
          <span
            style={{
              ...styles.oiVal,
              color: fut.change_oi >= 0 ? 'var(--green)' : 'var(--red)',
            }}
          >
            {fut.change_oi >= 0 ? '+' : ''}{fmt.oi(fut.change_oi)}
          </span>
        </div>
      </div>

      {/* Expiry */}
      <span style={styles.expiry}>{fmtExp(fut.expiry)}</span>
    </div>
  )
}

function abbrev(interp) {
  const map = {
    'FRESH LONG':  'F.LNG',
    'FRESH SHORT': 'F.SHT',
    'SHORT COVER': 'S.CVR',
    'LONG UNWIND': 'L.UWD',
    'NEUTRAL':     'NTRЛ',
  }
  return map[interp] ?? interp?.slice(0, 5) ?? '—'
}

function fmtExp(exp) {
  if (!exp) return ''
  const d = new Date(exp)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })
}

const styles = {
  panel: { display: 'flex', flexDirection: 'column', gap: 8, overflow: 'hidden' },
  strip: {
    display: 'flex',
    gap: 8,
    overflowX: 'auto',
    paddingBottom: 4,
  },
  card: {
    minWidth: 140,
    maxWidth: 140,
    background: 'var(--bg2)',
    border: '1px solid var(--border)',
    borderRadius: 8,
    padding: '10px 12px',
    display: 'flex',
    flexDirection: 'column',
    gap: 6,
    flexShrink: 0,
    transition: 'border-color 150ms ease',
  },
  cardTop: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  sym: {
    fontFamily: 'var(--font-sans)',
    fontWeight: 700,
    fontSize: 11,
    color: 'var(--text)',
    letterSpacing: '0.04em',
  },
  ltp: { display: 'flex', flexDirection: 'column', gap: 2 },
  ltpVal: { fontSize: 16, fontWeight: 600, color: 'var(--text)' },
  chg:    { fontSize: 10, fontWeight: 500 },
  oiRow:  { display: 'flex', gap: 8 },
  oiItem: { display: 'flex', flexDirection: 'column', gap: 1 },
  oiLabel: {
    fontSize: 8, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.08em', color: 'var(--text-dim)', textTransform: 'uppercase',
  },
  oiVal:  { fontSize: 11, color: 'var(--text-muted)' },
  expiry: { fontSize: 9, color: 'var(--text-dim)', letterSpacing: '0.04em' },
}
