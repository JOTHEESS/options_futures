import React, { useEffect, useRef, useState } from 'react'
import { dirClass } from '../utils/formatters.js'

/* Countdown resets to 60 s after each signal update */
const SIGNAL_INTERVAL = 60

export default function MLSignal({ ml }) {
  const {
    direction    = 'NEUTRAL',
    confidence   = 0,
    chips        = [],
    fired        = [],
    history      = [],
    signals_today = 0,
    accuracy     = 0,
    backtest_accuracy = null,
  } = ml

  const [countdown, setCountdown] = useState(SIGNAL_INTERVAL)
  const timerRef = useRef(null)

  // Reset countdown each time direction changes
  useEffect(() => {
    setCountdown(SIGNAL_INTERVAL)
    clearInterval(timerRef.current)
    timerRef.current = setInterval(() => {
      setCountdown(prev => (prev <= 1 ? SIGNAL_INTERVAL : prev - 1))
    }, 1000)
    return () => clearInterval(timerRef.current)
  }, [direction, confidence])

  const isBull = direction === 'BULLISH'
  const isBear = direction === 'BEARISH'
  const signalColor = isBull ? 'var(--green)' : isBear ? 'var(--red)' : 'var(--text-muted)'

  return (
    <div className='panel' style={styles.panel}>
      <div className='panel-title'>ML Signal Engine</div>

      {/* ── Main signal display ─────────────────────────────────── */}
      <div style={styles.signalBox}>
        {/* Arrow */}
        <div
          className={isBull ? 'signal-arrow-up' : isBear ? 'signal-arrow-down' : ''}
          style={{ fontSize: 36, lineHeight: 1, color: signalColor }}
        >
          {isBull ? '▲' : isBear ? '▼' : '◆'}
        </div>

        {/* Direction + confidence */}
        <div style={styles.signalText}>
          <span style={{ ...styles.dirLabel, color: signalColor }}>
            {direction}
          </span>
          <span style={styles.confLabel}>
            {confidence}% confidence
          </span>
        </div>

        {/* Countdown ring */}
        <div style={styles.countdownWrap}>
          <svg viewBox='0 0 36 36' style={{ width: 48, height: 48, transform: 'rotate(-90deg)' }}>
            <circle
              cx='18' cy='18' r='16'
              fill='none' stroke='var(--bg3)' strokeWidth='3'
            />
            <circle
              cx='18' cy='18' r='16'
              fill='none'
              stroke={signalColor}
              strokeWidth='3'
              strokeDasharray='100.5'
              strokeDashoffset={100.5 * (1 - countdown / SIGNAL_INTERVAL)}
              strokeLinecap='round'
              style={{ transition: 'stroke-dashoffset 1s linear' }}
            />
          </svg>
          <span style={styles.countdownVal}>{countdown}s</span>
        </div>
      </div>

      {/* ── 4 Chip indicators ───────────────────────────────────── */}
      <div style={styles.chipsWrap}>
        {chips.map(chip => {
          const on  = chip.direction !== 'NEUTRAL'
          const cls = chip.direction === 'BULL' ? 'bull' : chip.direction === 'BEAR' ? 'bear' : 'neutral'
          return (
            <div key={chip.name} style={styles.chipCard(on, chip.direction)}>
              <span style={styles.chipName}>{chip.name}</span>
              <span className={`badge ${cls}`} style={{ fontSize: 9 }}>
                {chip.label || chip.direction}
              </span>
              <div style={styles.chipDot(on, chip.direction)} />
            </div>
          )
        })}
      </div>

      {/* ── Today stats ─────────────────────────────────────────── */}
      <div style={styles.statsRow}>
        <StatBox label='Signals Today' value={signals_today} />
        <StatBox label='Accuracy (Live)' value={accuracy + '%'} />
        {backtest_accuracy !== null && (
          <StatBox label='Backtest (OOS)' value={backtest_accuracy + '%'} />
        )}
        <StatBox label='Next Update' value={countdown + 's'} />
      </div>

      {/* ── Signal history ──────────────────────────────────────── */}
      {history.length > 0 && (
        <div style={styles.historyWrap}>
          <span style={styles.historyTitle}>Recent Signals</span>
          {history.map((sig, i) => (
            <div key={i} style={styles.histRow}>
              <span style={{
                ...styles.histDir,
                color: sig.direction === 'BULLISH' ? 'var(--green)' : sig.direction === 'BEARISH' ? 'var(--red)' : 'var(--text-muted)',
              }}>
                {sig.direction === 'BULLISH' ? '▲' : sig.direction === 'BEARISH' ? '▼' : '◆'}
                {' '}{sig.direction}
              </span>
              <span style={styles.histConf}>{sig.confidence}%</span>
              <span style={styles.histTime}>{fmtTime(sig.timestamp)}</span>
              <span style={{ ...styles.histHit, color: 'var(--text-dim)' }}>
                {sig.hit === true ? '✓ HIT' : sig.hit === false ? '✗ MISS' : '—'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function StatBox({ label, value }) {
  return (
    <div style={styles.statBox}>
      <span style={styles.statLabel}>{label}</span>
      <span style={styles.statVal}>{value}</span>
    </div>
  )
}

function fmtTime(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleTimeString('en-IN', {
      hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
    })
  } catch { return '—' }
}

const styles = {
  panel: { display: 'flex', flexDirection: 'column', gap: 14 },

  signalBox: {
    display: 'flex', alignItems: 'center', gap: 16,
    padding: '12px 16px',
    background: 'var(--bg2)',
    borderRadius: 8,
    border: '1px solid var(--border)',
  },
  signalText: { display: 'flex', flexDirection: 'column', gap: 4, flex: 1 },
  dirLabel: { fontSize: 22, fontWeight: 700, fontFamily: 'var(--font-sans)', letterSpacing: 1 },
  confLabel: { fontSize: 12, color: 'var(--text-muted)' },

  countdownWrap: {
    position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center',
  },
  countdownVal: {
    position: 'absolute', fontSize: 10, fontWeight: 600, color: 'var(--text-muted)',
  },

  chipsWrap: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 },

  chipCard: (on, dir) => ({
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
    padding: '8px 10px',
    background: on
      ? (dir === 'BULL' ? 'rgba(34,197,94,0.07)' : 'rgba(239,68,68,0.07)')
      : 'var(--bg2)',
    border: `1px solid ${on
      ? (dir === 'BULL' ? 'rgba(34,197,94,0.25)' : 'rgba(239,68,68,0.25)')
      : 'var(--border)'}`,
    borderRadius: 6,
  }),
  chipName: {
    fontSize: 10, fontFamily: 'var(--font-sans)', fontWeight: 600,
    color: 'var(--text-muted)', letterSpacing: '0.05em',
  },
  chipDot: (on, dir) => ({
    width: 6, height: 6, borderRadius: '50%',
    background: on
      ? (dir === 'BULL' ? 'var(--green)' : 'var(--red)')
      : 'var(--bg3)',
  }),

  statsRow: {
    display: 'flex', gap: 10, flexWrap: 'wrap',
    padding: '10px 0',
    borderTop: '1px solid var(--border)',
  },
  statBox: {
    flex: 1, display: 'flex', flexDirection: 'column', gap: 2, alignItems: 'center',
  },
  statLabel: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    color: 'var(--text-muted)', letterSpacing: '0.08em', textTransform: 'uppercase',
  },
  statVal: { fontSize: 16, fontWeight: 600, color: 'var(--text)' },

  historyWrap: {
    display: 'flex', flexDirection: 'column', gap: 4,
    paddingTop: 8,
    borderTop: '1px solid var(--border)',
  },
  historyTitle: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    color: 'var(--text-muted)', letterSpacing: '0.1em', textTransform: 'uppercase',
    marginBottom: 2,
  },
  histRow: {
    display: 'flex', alignItems: 'center', gap: 8,
    padding: '4px 0',
    borderBottom: '1px solid var(--border)',
    fontSize: 10,
  },
  histDir:  { flex: 1, fontWeight: 600 },
  histConf: { color: 'var(--text-muted)', minWidth: 36 },
  histTime: { color: 'var(--text-dim)',   minWidth: 44 },
  histHit:  { minWidth: 40, textAlign: 'right', fontSize: 9, letterSpacing: '0.04em' },
}
