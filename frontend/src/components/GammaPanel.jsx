import React, { useMemo } from 'react'
import { fmt } from '../utils/formatters.js'

export default function GammaPanel({ gamma, spot }) {
  const {
    strikes        = [],
    net_gex_strike = {},
    net_gex        = 0,
    gamma_flip     = null,
    max_pain       = null,
    gex_regime     = '—',
    dealer_st      = '—',
    spot_vs_flip   = null,
  } = gamma

  // Build sorted bar data (show ±10 strikes around spot or all if fewer)
  const bars = useMemo(() => {
    if (!strikes.length) return []
    const sorted = [...strikes].sort((a, b) => a - b)
    // const vals   = sorted.map(s => ({ strike: s, gex: Number(net_gex_strike[s] ?? 0) }))
    const lookup = s => net_gex_strike[s] ?? net_gex_strike[String(s)] ?? net_gex_strike[`${s}.0`] ?? 0
    const vals = sorted.map(s => ({ strike: s, gex: Number(lookup(s)) }))
    const max    = Math.max(...vals.map(v => Math.abs(v.gex)), 0.001)
    return vals.map(v => ({ ...v, pct: (Math.abs(v.gex) / max) * 100 }))
  }, [strikes, net_gex_strike])

  const flipColor = gex_regime === 'POSITIVE' ? 'var(--green)' : 'var(--red)'

  return (
    <div className='panel' style={styles.panel}>
      <div className='panel-title'>Gamma Exposure (GEX)</div>

      {/* ── Key metrics ─────────────────────────────────────────── */}
      <div style={styles.metricsRow}>
        <Metric label='NET GEX'
          value={(net_gex >= 0 ? '+' : '') + fmt.d2(net_gex) + 'B'}
          cls={net_gex >= 0 ? 'pos' : 'neg'} />
        <Metric label='GAMMA FLIP'  value={fmt.strike(gamma_flip)} cls='cyan' />
        <Metric label='MAX PAIN'    value={fmt.strike(max_pain)}   cls='amber' />
        <Metric
          label='SPOT vs FLIP'
          value={spot_vs_flip != null ? (spot_vs_flip >= 0 ? '+' : '') + fmt.d2(spot_vs_flip) : '—'}
          cls={spot_vs_flip != null ? (spot_vs_flip >= 0 ? 'pos' : 'neg') : 'neu'} />
        <div style={styles.badgeGroup}>
          <span style={styles.badgeLabel}>GEX REGIME</span>
          <span className={`badge ${gex_regime === 'POSITIVE' ? 'bull' : 'bear'}`}>
            {gex_regime}
          </span>
        </div>
        <div style={styles.badgeGroup}>
          <span style={styles.badgeLabel}>DEALER</span>
          <span className={`badge ${dealer_st === 'STABILIZING' ? 'cyan' : 'amber'}`}>
            {dealer_st}
          </span>
        </div>
      </div>

      {/* ── GEX bar chart ────────────────────────────────────────── */}
      {bars.length > 0 ? (
        <div style={styles.chartWrap}>
          {bars.map(bar => (
            <GexBar
              key={bar.strike}
              bar={bar}
              spot={spot}
              gammaFlip={gamma_flip}
              maxPain={max_pain}
            />
          ))}
        </div>
      ) : (
        <div style={{ color: 'var(--text-dim)', fontSize: 12, textAlign: 'center', padding: 20 }}>
          Waiting for data…
        </div>
      )}

      {/* ── Legend ───────────────────────────────────────────────── */}
      <div style={styles.legend}>
        <LegItem color='var(--green)'  label='Call GEX (positive)' />
        <LegItem color='var(--red)'    label='Put GEX (negative)' />
        <LegItem color='var(--cyan)'   label='Spot' dotted />
        <LegItem color={flipColor}     label='Gamma Flip' dotted />
        <LegItem color='var(--amber)'  label='Max Pain' dotted />
      </div>
    </div>
  )
}

function GexBar({ bar, spot, gammaFlip, maxPain }) {
  const isCall    = bar.gex >= 0
  const barColor  = isCall ? 'var(--green)' : 'var(--red)'
  const isSpot    = spot && Math.abs(bar.strike - spot) < 1
  const isFlip    = gammaFlip && Math.abs(bar.strike - gammaFlip) < 0.5
  const isPain    = maxPain && Math.abs(bar.strike - maxPain) < 0.5

  return (
    <div style={styles.barRow}>
      {/* Strike label */}
      <div style={styles.strikeLabel}>
        <span style={{
          ...styles.strikeTxt,
          color: isSpot ? 'var(--cyan)' : isPain ? 'var(--amber)' : isFlip ? (bar.gex >= 0 ? 'var(--green)' : 'var(--red)') : 'var(--text-muted)',
          fontWeight: isSpot ? 700 : 400,
        }}>
          {bar.strike}
        </span>
        {isSpot && <span style={styles.marker('var(--cyan)')}>◆ SPOT</span>}
        {isFlip && <span style={styles.marker('var(--green)')}>⊕ FLIP</span>}
        {isPain && <span style={styles.marker('var(--amber)')}>★ PAIN</span>}
      </div>

      {/* Bar track */}
      <div style={styles.barTrack}>
        <div
          style={{
            width: `${bar.pct}%`,
            height: '100%',
            background: barColor,
            opacity: 0.75,
            borderRadius: 2,
            transition: 'width 300ms ease',
          }}
        />
      </div>

      {/* GEX value */}
      <span
        style={{
          ...styles.gexVal,
          color: isCall ? 'var(--green)' : 'var(--red)',
        }}
      >
        {(bar.gex >= 0 ? '+' : '') + bar.gex.toFixed(3)}B
      </span>
    </div>
  )
}

function Metric({ label, value, cls }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <span style={styles.metricLabel}>{label}</span>
      <span className={cls} style={{ fontSize: 14, fontWeight: 500 }}>{value}</span>
    </div>
  )
}

function LegItem({ color, label, dotted }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
      <div style={{
        width: 14, height: 3, borderRadius: 2,
        background: dotted ? 'transparent' : color,
        border: dotted ? `1px dashed ${color}` : 'none',
      }} />
      <span style={{ fontSize: 9, color: 'var(--text-dim)' }}>{label}</span>
    </div>
  )
}

const styles = {
  panel: { display: 'flex', flexDirection: 'column', gap: 12 },
  metricsRow: {
    display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'flex-end',
  },
  metricLabel: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.1em', color: 'var(--text-muted)', textTransform: 'uppercase',
  },
  badgeGroup: {
    display: 'flex', flexDirection: 'column', gap: 4,
  },
  badgeLabel: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.1em', color: 'var(--text-muted)', textTransform: 'uppercase',
  },
  chartWrap: {
    display: 'flex',
    flexDirection: 'column',
    gap: 3,
    overflowY: 'auto',
    maxHeight: '45vh',
    paddingRight: 4,
  },
  barRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    height: 18,
  },
  strikeLabel: {
    display: 'flex', alignItems: 'center', gap: 4,
    minWidth: 80,
  },
  strikeTxt: {
    fontSize: 10, fontFamily: 'var(--font-mono)',
  },
  marker: (color) => ({
    fontSize: 8, color, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.06em',
  }),
  barTrack: {
    flex: 1, height: 10, background: 'var(--bg3)', borderRadius: 2, overflow: 'hidden',
  },
  gexVal: {
    fontSize: 9, minWidth: 60, textAlign: 'right', fontFamily: 'var(--font-mono)',
  },
  legend: {
    display: 'flex', gap: 12, flexWrap: 'wrap', paddingTop: 4,
    borderTop: '1px solid var(--border)',
  },
}
