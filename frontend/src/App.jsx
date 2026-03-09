import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useWebSocket } from './hooks/useWebSocket.js'
import Header        from './components/Header.jsx'
import SummaryBar    from './components/SummaryBar.jsx'
import OrderFlowPanel from './components/OrderFlowPanel.jsx'
import FuturesStrip  from './components/FuturesStrip.jsx'
import OptionsChain  from './components/OptionsChain.jsx'
import GammaPanel    from './components/GammaPanel.jsx'
import MLSignal      from './components/MLSignal.jsx'

export default function App() {
  const { data, status, send } = useWebSocket()

  // Local control state (mirrored to backend via WS)
  const [underlying,  setUnderlying]  = useState('NIFTY')
  const [expiryType,  setExpiryType]  = useState('weekly')   // 'weekly' | 'monthly'
  const [selExpiry,   setSelExpiry]   = useState(null)

  // Derived from WS payload
  const expiries  = data?.expiries  ?? []
  const spot      = data?.spot      ?? 0
  const atm       = data?.atm_strike ?? 0
  const summary   = data?.summary   ?? {}
  const orderFlow = data?.order_flow ?? {}
  const chain     = data?.chain     ?? []
  const futures   = data?.futures   ?? []
  const gamma     = data?.gamma     ?? {}
  const ml        = data?.ml        ?? {}
  const mktOpen   = data?.market_open ?? false

  // Filter expiries by weekly / monthly
  const filteredExpiries = useMemo(() => {
    if (!expiries.length) return []
    // weekly ≡ not the last Thursday of the month
    // We do a lightweight client-side check
    return expiries.filter(exp => {
      const d = new Date(exp)
      if (expiryType === 'monthly') {
        // last Thursday?
        const last = new Date(d.getFullYear(), d.getMonth() + 1, 0)
        while (last.getDay() !== 4) last.setDate(last.getDate() - 1)
        return d.getDate() === last.getDate()
      }
      // weekly = all
      return true
    })
  }, [expiries, expiryType])

  // Auto-select first expiry when list changes
  useEffect(() => {
    if (filteredExpiries.length && !filteredExpiries.includes(selExpiry)) {
      const next = filteredExpiries[0]
      setSelExpiry(next)
      send({ action: 'set_expiry', expiry: next })
    }
  }, [filteredExpiries])  // eslint-disable-line

  const handleUnderlying = useCallback((u) => {
    setUnderlying(u)
    setSelExpiry(null)
    send({ action: 'set_underlying', underlying: u })
  }, [send])

  const handleExpiry = useCallback((exp) => {
    setSelExpiry(exp)
    send({ action: 'set_expiry', expiry: exp })
  }, [send])

  return (
    <div style={styles.root}>
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <Header
        underlying={underlying}
        expiryType={expiryType}
        selExpiry={selExpiry}
        expiries={filteredExpiries}
        spot={spot}
        mktOpen={mktOpen}
        wsStatus={status}
        onUnderlying={handleUnderlying}
        onExpiryType={setExpiryType}
        onExpiry={handleExpiry}
      />

      {/* ── Summary bar ────────────────────────────────────────────────── */}
      <SummaryBar summary={summary} spot={spot} />

      {/* ── Row: Order flow + Futures strip ────────────────────────────── */}
      <div style={styles.midRow}>
        <OrderFlowPanel orderFlow={orderFlow} />
        <FuturesStrip futures={futures} />
      </div>

      {/* ── Options chain ──────────────────────────────────────────────── */}
      <OptionsChain
        chain={chain}
        spot={spot}
        atm={atm}
        underlying={underlying}
        expiry={selExpiry}
      />

      {/* ── Row: Gamma panel + ML Signal ───────────────────────────────── */}
      <div style={styles.bottomRow}>
        <GammaPanel gamma={gamma} spot={spot} />
        <MLSignal   ml={ml} />
      </div>
    </div>
  )
}

const styles = {
  root: {
    minHeight: '100vh',
    background: 'var(--bg)',
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
    padding: '8px',
  },
  midRow: {
    display: 'grid',
    gridTemplateColumns: '300px 1fr',
    gap: '8px',
  },
  bottomRow: {
    display: 'grid',
    gridTemplateColumns: '1fr 380px',
    gap: '8px',
  },
}
