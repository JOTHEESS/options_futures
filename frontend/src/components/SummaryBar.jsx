import React from 'react'
import { fmt, colorClass } from '../utils/formatters.js'

export default function SummaryBar({ summary, spot }) {
  const {
    call_oi, put_oi, pcr, net_gex, gamma_flip,
    max_pain, atm_iv, vix, net_od, gex_regime, dealer_st, spot_vs_flip,
  } = summary

  const gexColor = gex_regime === 'POSITIVE' ? 'pos' : gex_regime === 'NEGATIVE' ? 'neg' : 'neu'
  const odColor  = net_od > 0 ? 'pos' : net_od < 0 ? 'neg' : 'neu'

  return (
    <div style={styles.bar} className='panel'>
      <StatItem label='CALL OI'   value={fmt.oi(call_oi)} />
      <Sep />
      <StatItem label='PUT OI'    value={fmt.oi(put_oi)} />
      <Sep />
      <StatItem
        label='PCR (OI)'
        value={fmt.pcr(pcr)}
        cls={pcr > 1 ? 'pos' : pcr < 1 ? 'neg' : 'neu'}
      />
      <Sep />
      <StatItem
        label='NET GEX'
        value={net_gex != null ? (net_gex >= 0 ? '+' : '') + fmt.d2(net_gex) + 'B' : '—'}
        cls={gexColor}
      />
      <Sep />
      <StatItem label='GAMMA FLIP'  value={fmt.strike(gamma_flip)} cls='cyan' />
      <Sep />
      <StatItem
        label='SPOT vs FLIP'
        value={spot_vs_flip != null ? (spot_vs_flip >= 0 ? '+' : '') + fmt.d2(spot_vs_flip) : '—'}
        cls={spot_vs_flip >= 0 ? 'pos' : 'neg'}
      />
      <Sep />
      <StatItem label='MAX PAIN'    value={fmt.strike(max_pain)} cls='amber' />
      <Sep />
      <StatItem label='ATM IV'      value={fmt.iv(atm_iv)} />
      <Sep />
      <StatItem label='INDIA VIX'   value={vix ? fmt.d2(vix) : '—'} />
      <Sep />
      <StatItem
        label='NET ORDER Δ'
        value={net_od != null ? (net_od >= 0 ? '+' : '') + fmt.compact(net_od) : '—'}
        cls={odColor}
      />
      <Sep />
      <div style={styles.regimeBadge}>
        <span style={styles.regLabel}>GEX REGIME</span>
        <span className={`badge ${gex_regime === 'POSITIVE' ? 'bull' : 'bear'}`}>
          {gex_regime ?? '—'}
        </span>
      </div>
      <Sep />
      <div style={styles.regimeBadge}>
        <span style={styles.regLabel}>DEALER MODE</span>
        <span className={`badge ${dealer_st === 'STABILIZING' ? 'cyan' : 'amber'}`}>
          {dealer_st ?? '—'}
        </span>
      </div>
    </div>
  )
}

function StatItem({ label, value, cls = '' }) {
  return (
    <div style={styles.stat}>
      <span style={styles.label}>{label}</span>
      <span className={cls} style={styles.value}>{value ?? '—'}</span>
    </div>
  )
}

function Sep() {
  return <div className='divider' />
}

const styles = {
  bar: {
    display: 'flex',
    alignItems: 'center',
    gap: 14,
    padding: '10px 16px',
    overflowX: 'auto',
    flexWrap: 'nowrap',
  },
  stat: {
    display: 'flex',
    flexDirection: 'column',
    gap: 2,
    minWidth: 'max-content',
  },
  label: {
    fontSize: 9,
    fontFamily: 'var(--font-sans)',
    fontWeight: 600,
    letterSpacing: '0.1em',
    color: 'var(--text-muted)',
    textTransform: 'uppercase',
  },
  value: {
    fontSize: 14,
    fontWeight: 500,
    color: 'var(--text)',
  },
  regimeBadge: {
    display: 'flex',
    flexDirection: 'column',
    gap: 4,
    minWidth: 'max-content',
  },
  regLabel: {
    fontSize: 9,
    fontFamily: 'var(--font-sans)',
    fontWeight: 600,
    letterSpacing: '0.1em',
    color: 'var(--text-muted)',
    textTransform: 'uppercase',
  },
}
