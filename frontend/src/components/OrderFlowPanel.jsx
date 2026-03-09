import React from 'react'
import { fmt, interpClass } from '../utils/formatters.js'

export default function OrderFlowPanel({ orderFlow }) {
  const {
    buy_qty   = 0,
    sell_qty  = 0,
    net_delta = 0,
    buy_pressure = 0.5,
    oi_interp    = '—',
    call_vol  = 0,
    put_vol   = 0,
    vol_delta = 0,
  } = orderFlow

  const buyPct  = Math.round(buy_pressure * 100)
  const sellPct = 100 - buyPct

  return (
    <div className='panel' style={styles.panel}>
      <div className='panel-title'>Order Flow</div>

      {/* ── Buy vs Sell quantities ──────────────────────────────────────── */}
      <div style={styles.row}>
        <Stat label='BUY QTY'  value={fmt.compact(buy_qty)}  cls='pos' />
        <Stat label='SELL QTY' value={fmt.compact(sell_qty)} cls='neg' />
        <Stat
          label='NET Δ'
          value={(net_delta >= 0 ? '+' : '') + fmt.compact(net_delta)}
          cls={net_delta >= 0 ? 'pos' : 'neg'}
        />
      </div>

      {/* ── Buy / Sell pressure bar ────────────────────────────────────── */}
      <div style={styles.pressureWrap}>
        <span className='pos' style={styles.pressureLbl}>{buyPct}% BUY</span>
        <div style={styles.pressureTrack}>
          <div
            style={{
              width: `${buyPct}%`,
              height: '100%',
              background: 'linear-gradient(90deg, var(--green), rgba(34,197,94,0.5))',
              borderRadius: '3px 0 0 3px',
              transition: 'width 400ms ease',
            }}
          />
          <div
            style={{
              width: `${sellPct}%`,
              height: '100%',
              background: 'linear-gradient(90deg, rgba(239,68,68,0.5), var(--red))',
              borderRadius: '0 3px 3px 0',
              transition: 'width 400ms ease',
            }}
          />
        </div>
        <span className='neg' style={styles.pressureLbl}>{sellPct}% SELL</span>
      </div>

      {/* ── Volume delta ───────────────────────────────────────────────── */}
      <div style={styles.row}>
        <Stat label='CALL VOL'  value={fmt.compact(call_vol)}  cls='pos' />
        <Stat label='PUT VOL'   value={fmt.compact(put_vol)}   cls='neg' />
        <Stat
          label='VOL Δ'
          value={(vol_delta >= 0 ? '+' : '') + fmt.compact(vol_delta)}
          cls={vol_delta >= 0 ? 'pos' : 'neg'}
        />
      </div>

      {/* ── OI interpretation ──────────────────────────────────────────── */}
      <div style={styles.interpRow}>
        <span style={styles.interpLabel}>OI SIGNAL</span>
        <span className={`badge ${interpClass(oi_interp)}`} style={{ fontSize: 12 }}>
          {oi_interp}
        </span>
      </div>
    </div>
  )
}

function Stat({ label, value, cls = '' }) {
  return (
    <div style={statStyles.wrap}>
      <span style={statStyles.label}>{label}</span>
      <span className={cls} style={statStyles.value}>{value}</span>
    </div>
  )
}

const statStyles = {
  wrap:  { display: 'flex', flexDirection: 'column', gap: 2 },
  label: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.1em', color: 'var(--text-muted)', textTransform: 'uppercase',
  },
  value: { fontSize: 15, fontWeight: 500 },
}

const styles = {
  panel: { display: 'flex', flexDirection: 'column', gap: 14 },
  row: { display: 'flex', justifyContent: 'space-between' },
  pressureWrap: {
    display: 'flex', alignItems: 'center', gap: 8,
  },
  pressureTrack: {
    flex: 1, height: 8, borderRadius: 4,
    background: 'var(--bg3)',
    display: 'flex', overflow: 'hidden',
  },
  pressureLbl: {
    fontSize: 10, fontWeight: 600, minWidth: 52, letterSpacing: '0.04em',
  },
  interpRow: {
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
    marginTop: 2,
  },
  interpLabel: {
    fontSize: 9, fontFamily: 'var(--font-sans)', fontWeight: 600,
    letterSpacing: '0.1em', color: 'var(--text-muted)', textTransform: 'uppercase',
  },
}
