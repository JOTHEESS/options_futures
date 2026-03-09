import React, { useEffect, useState } from 'react'
import { fmt } from '../utils/formatters.js'

const UNDERLYINGS = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'RELIANCE']

function LiveClock() {
  const [time, setTime] = useState('')
  useEffect(() => {
    const tick = () => {
      const now = new Date()
      setTime(
        now.toLocaleTimeString('en-IN', {
          timeZone: 'Asia/Kolkata',
          hour12: false,
          hour: '2-digit', minute: '2-digit', second: '2-digit',
        })
      )
    }
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [])
  return <span style={{ color: 'var(--cyan)', letterSpacing: '0.06em' }}>{time} IST</span>
}

export default function Header({
  underlying, expiryType, selExpiry, expiries, spot,
  mktOpen, wsStatus, onUnderlying, onExpiryType, onExpiry,
}) {
  return (
    <header style={styles.header}>
      {/* ── Left: branding ─────────────────────────────────────────────── */}
      <div style={styles.brand}>
        <span style={styles.logo}>F&O</span>
        <span style={styles.logoSub}>DASHBOARD</span>
      </div>

      {/* ── Underlying tabs ────────────────────────────────────────────── */}
      <div style={styles.group}>
        <span style={styles.groupLabel}>UNDERLYING</span>
        <div style={styles.tabs}>
          {UNDERLYINGS.map(u => (
            <button
              key={u}
              className={`chip${u === underlying ? ' active' : ''}`}
              onClick={() => onUnderlying(u)}
            >{u}</button>
          ))}
        </div>
      </div>

      {/* ── Expiry type toggle ─────────────────────────────────────────── */}
      <div style={styles.group}>
        <span style={styles.groupLabel}>EXPIRY TYPE</span>
        <div style={styles.tabs}>
          {['weekly', 'monthly'].map(t => (
            <button
              key={t}
              className={`chip${t === expiryType ? ' active' : ''}`}
              onClick={() => onExpiryType(t)}
            >{t.charAt(0).toUpperCase() + t.slice(1)}</button>
          ))}
        </div>
      </div>

      {/* ── Expiry date selector ───────────────────────────────────────── */}
      <div style={styles.group}>
        <span style={styles.groupLabel}>EXPIRY DATE</span>
        <select
          value={selExpiry ?? ''}
          onChange={e => onExpiry(e.target.value)}
          style={{ minWidth: 120 }}
        >
          {expiries.length === 0
            ? <option value=''>Loading…</option>
            : expiries.map(exp => (
                <option key={exp} value={exp}>{formatExpiry(exp)}</option>
              ))
          }
        </select>
      </div>

      {/* ── Spot price ─────────────────────────────────────────────────── */}
      {spot > 0 && (
        <div style={styles.spotBox}>
          <span style={styles.spotLabel}>{underlying === 'ALL' ? 'MARKET' : underlying}</span>
          <span style={styles.spotVal}>{fmt.d2(spot)}</span>
        </div>
      )}

      {/* ── Right: clock + status ──────────────────────────────────────── */}
      <div style={styles.right}>
        <LiveClock />
        <div style={styles.statusRow}>
          <span
            className={`badge ${mktOpen ? 'bull' : 'neutral'}`}
            style={{ fontSize: 11 }}
          >
            {mktOpen ? '● OPEN' : '○ CLOSED'}
          </span>
          <div className={`live-dot${wsStatus !== 'open' ? ' dead' : ''}`} />
        </div>
      </div>
    </header>
  )
}

function formatExpiry(exp) {
  if (!exp) return ''
  const d = new Date(exp)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit' })
}

const styles = {
  header: {
    display: 'flex',
    alignItems: 'center',
    gap: 20,
    padding: '8px 14px',
    background: 'var(--bg1)',
    border: '1px solid var(--border)',
    borderRadius: 'var(--radius-lg)',
    flexWrap: 'wrap',
  },
  brand: {
    display: 'flex',
    flexDirection: 'column',
    lineHeight: 1.1,
    marginRight: 4,
  },
  logo: {
    fontFamily: 'var(--font-sans)',
    fontWeight: 700,
    fontSize: 18,
    color: 'var(--cyan)',
    letterSpacing: 2,
  },
  logoSub: {
    fontFamily: 'var(--font-sans)',
    fontWeight: 600,
    fontSize: 8,
    color: 'var(--text-dim)',
    letterSpacing: 4,
  },
  group: {
    display: 'flex',
    flexDirection: 'column',
    gap: 4,
  },
  groupLabel: {
    fontFamily: 'var(--font-sans)',
    fontSize: 9,
    fontWeight: 600,
    letterSpacing: '0.12em',
    color: 'var(--text-dim)',
    textTransform: 'uppercase',
  },
  tabs: {
    display: 'flex',
    gap: 4,
  },
  spotBox: {
    display: 'flex',
    flexDirection: 'column',
    gap: 2,
    marginLeft: 'auto',
    textAlign: 'right',
  },
  spotLabel: {
    fontSize: 9,
    fontFamily: 'var(--font-sans)',
    fontWeight: 600,
    letterSpacing: '0.1em',
    color: 'var(--text-dim)',
  },
  spotVal: {
    fontSize: 22,
    fontWeight: 600,
    color: 'var(--cyan)',
    letterSpacing: 1,
  },
  right: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-end',
    gap: 6,
    marginLeft: 4,
  },
  statusRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
  },
}
