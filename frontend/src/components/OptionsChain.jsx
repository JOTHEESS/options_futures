import React, { useMemo } from 'react'
import { fmt } from '../utils/formatters.js'

/* Number of strikes on each side of ATM to display */
const DEPTH = 20

export default function OptionsChain({ chain, spot, atm, underlying, expiry }) {
  // Split into call / put maps keyed by strike
  const { callMap, putMap, sortedStrikes, maxCallOi, maxPutOi, maxGex } = useMemo(() => {
    const cMap = {}, pMap = {}
    let maxCOi = 1, maxPOi = 1, maxG = 0.001

    for (const item of chain) {
      if (item.type === 'CE') {
        cMap[item.strike] = item
        maxCOi = Math.max(maxCOi, item.oi)
        maxG   = Math.max(maxG, Math.abs(item.gex))
      } else {
        pMap[item.strike] = item
        maxPOi = Math.max(maxPOi, item.oi)
        maxG   = Math.max(maxG, Math.abs(item.gex))
      }
    }

    const strikes = [...new Set([...Object.keys(cMap), ...Object.keys(pMap)])]
      .map(Number)
      .sort((a, b) => a - b)

    return { callMap: cMap, putMap: pMap, sortedStrikes: strikes, maxCallOi: maxCOi, maxPutOi: maxPOi, maxGex: maxG }
  }, [chain])

  // Find visible window of 2*DEPTH+1 strikes centred on ATM
  const visibleStrikes = useMemo(() => {
    if (!sortedStrikes.length) return []
    const atmStrike = atm || spot
    const atmIdx = sortedStrikes.reduce((best, s, i) =>
      Math.abs(s - atmStrike) < Math.abs(sortedStrikes[best] - atmStrike) ? i : best, 0)
    const lo = Math.max(0, atmIdx - DEPTH)
    const hi = Math.min(sortedStrikes.length - 1, atmIdx + DEPTH)
    return sortedStrikes.slice(lo, hi + 1)
  }, [sortedStrikes, atm, spot])

  if (!visibleStrikes.length) {
    return (
      <div className='panel' style={{ padding: '16px' }}>
        <div className='panel-title'>Options Chain — {underlying} {expiry ?? ''}</div>
        <div style={{ color: 'var(--text-dim)', textAlign: 'center', padding: 24 }}>
          Waiting for data…
        </div>
      </div>
    )
  }

  const atmStrike = atm || spot

  return (
    <div className='panel' style={styles.panel}>
      <div style={styles.titleRow}>
        <span className='panel-title' style={{ marginBottom: 0 }}>
          Options Chain
        </span>
        <span style={styles.sub}>{underlying} · {expiry}</span>
        <span style={styles.sub}>Spot <span className='cyan'>{fmt.d2(spot)}</span></span>
        <span style={styles.sub}>ATM <span className='cyan'>{fmt.strike(atmStrike)}</span></span>
      </div>

      <div style={styles.tableWrap}>
        <table style={styles.table}>
          <thead>
            <tr>
              {/* CALLS columns */}
              <TH label='OI'       side='call' />
              <TH label='ΔOI'      side='call' />
              <TH label='OI %'     side='call' />
              <TH label='GEX'      side='call' />
              <TH label='Volume'   side='call' />
              <TH label='IV'       side='call' />
              <TH label='Δ'        side='call' />
              <TH label='LTP'      side='call' />
              <TH label='Bid'      side='call' />
              <TH label='Ask'      side='call' />
              {/* Strike */}
              <th style={styles.thStrike}>STRIKE</th>
              {/* PUTS columns */}
              <TH label='Bid'      side='put' />
              <TH label='Ask'      side='put' />
              <TH label='LTP'      side='put' />
              <TH label='Δ'        side='put' />
              <TH label='IV'       side='put' />
              <TH label='Volume'   side='put' />
              <TH label='GEX'      side='put' />
              <TH label='OI %'     side='put' />
              <TH label='ΔOI'      side='put' />
              <TH label='OI'       side='put' />
            </tr>
          </thead>
          <tbody>
            {visibleStrikes.map(strike => {
              const ce   = callMap[strike]
              const pe   = putMap[strike]
              const isATM = Math.abs(strike - atmStrike) < 0.01
              return (
                <ChainRow
                  key={strike}
                  strike={strike}
                  ce={ce}
                  pe={pe}
                  isATM={isATM}
                  maxCOi={maxCallOi}
                  maxPOi={maxPutOi}
                  maxGex={maxGex}
                />
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function TH({ label, side }) {
  return (
    <th style={side === 'call' ? styles.thCall : styles.thPut}>
      {label}
    </th>
  )
}

function ChainRow({ strike, ce, pe, isATM, maxCOi, maxPOi, maxGex }) {
  const rowStyle = isATM
    ? { ...styles.tr, background: 'var(--atm-bg)', borderTop: '1px solid var(--atm-border)', borderBottom: '1px solid var(--atm-border)' }
    : styles.tr

  return (
    <tr style={rowStyle}>
      {/* ── CALL cells ─────────────────────────────────────────── */}
      <td style={styles.tdCall}>{fmt.oi(ce?.oi)}</td>
      <td style={styles.tdCall}>
        <span className={ce?.change_oi >= 0 ? 'pos' : 'neg'}>
          {ce?.change_oi != null ? (ce.change_oi >= 0 ? '+' : '') + fmt.oi(ce.change_oi) : '—'}
        </span>
      </td>
      <td style={styles.tdCall}>
        <OiBar pct={ce?.oi_pct ?? 0} side='call' />
      </td>
      <td style={styles.tdCall}>
        <GexCell gex={ce?.gex} maxGex={maxGex} side='call' />
      </td>
      <td style={styles.tdCall}>{fmt.compact(ce?.volume)}</td>
      <td style={styles.tdCall}>{fmt.iv(ce?.iv)}</td>
      <td style={styles.tdCall}>{fmt.delta(ce?.delta)}</td>
      <td style={{ ...styles.tdCall, fontWeight: 500 }}>{fmt.price(ce?.ltp)}</td>
      <td style={{ ...styles.tdCall, color: 'var(--text-muted)' }}>{fmt.price(ce?.bid)}</td>
      <td style={{ ...styles.tdCall, color: 'var(--text-muted)' }}>{fmt.price(ce?.ask)}</td>

      {/* ── Strike ─────────────────────────────────────────────── */}
      <td style={isATM ? styles.tdStrikeATM : styles.tdStrike}>
        {fmt.strike(strike)}
        {isATM && <span style={styles.atmBadge}>ATM</span>}
      </td>

      {/* ── PUT cells ──────────────────────────────────────────── */}
      <td style={{ ...styles.tdPut, color: 'var(--text-muted)' }}>{fmt.price(pe?.bid)}</td>
      <td style={{ ...styles.tdPut, color: 'var(--text-muted)' }}>{fmt.price(pe?.ask)}</td>
      <td style={{ ...styles.tdPut, fontWeight: 500 }}>{fmt.price(pe?.ltp)}</td>
      <td style={styles.tdPut}>{fmt.delta(pe?.delta)}</td>
      <td style={styles.tdPut}>{fmt.iv(pe?.iv)}</td>
      <td style={styles.tdPut}>{fmt.compact(pe?.volume)}</td>
      <td style={styles.tdPut}>
        <GexCell gex={pe?.gex} maxGex={maxGex} side='put' />
      </td>
      <td style={styles.tdPut}>
        <OiBar pct={pe?.oi_pct ?? 0} side='put' />
      </td>
      <td style={styles.tdPut}>
        <span className={pe?.change_oi >= 0 ? 'pos' : 'neg'}>
          {pe?.change_oi != null ? (pe.change_oi >= 0 ? '+' : '') + fmt.oi(pe.change_oi) : '—'}
        </span>
      </td>
      <td style={styles.tdPut}>{fmt.oi(pe?.oi)}</td>
    </tr>
  )
}

function OiBar({ pct, side }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 4, minWidth: 60 }}>
      <div style={{ flex: 1, height: 4, background: 'var(--bg3)', borderRadius: 2, overflow: 'hidden' }}>
        <div
          style={{
            width: `${Math.min(pct, 100)}%`,
            height: '100%',
            background: side === 'call' ? 'var(--green)' : 'var(--red)',
            opacity: 0.7,
            borderRadius: 2,
            transition: 'width 300ms ease',
          }}
        />
      </div>
      <span style={{ fontSize: 9, color: 'var(--text-dim)', minWidth: 24 }}>
        {pct?.toFixed(0)}%
      </span>
    </div>
  )
}

function GexCell({ gex, maxGex, side }) {
  if (gex == null) return <span style={{ color: 'var(--text-dim)' }}>—</span>
  const abs   = Math.abs(gex)
  const pct   = maxGex > 0 ? Math.min(abs / maxGex * 100, 100) : 0
  const color = side === 'call' ? 'var(--green)' : 'var(--red)'
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 60 }}>
      <div style={{ height: 4, background: 'var(--bg3)', borderRadius: 2, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, opacity: 0.65, borderRadius: 2, transition: 'width 300ms ease' }} />
      </div>
      <span style={{ fontSize: 9, color }}>{(gex >= 0 ? '+' : '') + gex?.toFixed(3)}B</span>
    </div>
  )
}

const thBase = {
  padding: '6px 6px',
  fontSize: 9,
  fontFamily: 'var(--font-sans)',
  fontWeight: 600,
  letterSpacing: '0.08em',
  textTransform: 'uppercase',
  whiteSpace: 'nowrap',
  borderBottom: '1px solid var(--border)',
  position: 'sticky',
  top: 0,
  zIndex: 1,
}

const styles = {
  panel: {
    display: 'flex', flexDirection: 'column', gap: 10, overflow: 'hidden',
  },
  titleRow: {
    display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap',
  },
  sub: {
    fontSize: 11, color: 'var(--text-muted)',
    fontFamily: 'var(--font-mono)',
  },
  tableWrap: {
    overflowX: 'auto',
    overflowY: 'auto',
    maxHeight: '55vh',
    borderRadius: 6,
    border: '1px solid var(--border)',
  },
  table: {
    width: '100%',
    borderCollapse: 'collapse',
    fontSize: 11,
  },
  thCall: {
    ...thBase,
    color: 'var(--green)',
    background: 'rgba(34,197,94,0.07)',
    textAlign: 'right',
  },
  thPut: {
    ...thBase,
    color: 'var(--red)',
    background: 'rgba(239,68,68,0.07)',
    textAlign: 'left',
  },
  thStrike: {
    ...thBase,
    color: 'var(--cyan)',
    background: 'var(--bg2)',
    textAlign: 'center',
    minWidth: 72,
  },
  tr: {
    borderBottom: '1px solid var(--border)',
    transition: 'background 120ms',
  },
  tdBase: {
    padding: '5px 6px',
    whiteSpace: 'nowrap',
    fontSize: 11,
  },
  get tdCall() {
    return { ...this.tdBase, background: 'var(--call-bg)', textAlign: 'right' }
  },
  get tdPut() {
    return { ...this.tdBase, background: 'var(--put-bg)', textAlign: 'left' }
  },
  tdStrike: {
    padding: '5px 8px',
    textAlign: 'center',
    fontWeight: 600,
    fontSize: 12,
    color: 'var(--text)',
    background: 'var(--bg2)',
    whiteSpace: 'nowrap',
    minWidth: 72,
  },
  tdStrikeATM: {
    padding: '5px 8px',
    textAlign: 'center',
    fontWeight: 700,
    fontSize: 13,
    color: 'var(--cyan)',
    background: 'var(--bg2)',
    whiteSpace: 'nowrap',
    minWidth: 72,
    position: 'relative',
  },
  atmBadge: {
    display: 'block',
    fontSize: 8,
    color: 'var(--cyan)',
    letterSpacing: 1,
    opacity: 0.7,
    fontFamily: 'var(--font-sans)',
  },
}
