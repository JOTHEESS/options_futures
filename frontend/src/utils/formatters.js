/** Number / string formatting utilities */

export const fmt = {
  /** 2 decimal places */
  d2: (v) => (v == null ? '—' : Number(v).toFixed(2)),

  /** 0 decimal places */
  d0: (v) => (v == null ? '—' : Math.round(Number(v)).toLocaleString('en-IN')),

  /** Smart: ≥1 cr → X.XXCr, ≥1 L → X.XXL, else raw */
  oi: (v) => {
    if (v == null) return '—'
    const n = Number(v)
    if (Math.abs(n) >= 1e7) return (n / 1e7).toFixed(2) + 'Cr'
    if (Math.abs(n) >= 1e5) return (n / 1e5).toFixed(2) + 'L'
    return Math.round(n).toLocaleString('en-IN')
  },

  /** GEX in billions */
  gex: (v) => {
    if (v == null) return '—'
    const n = Number(v)
    return (n >= 0 ? '+' : '') + n.toFixed(3) + 'B'
  },

  /** Percentage */
  pct: (v) => (v == null ? '—' : Number(v).toFixed(2) + '%'),

  /** PCR */
  pcr: (v) => (v == null ? '—' : Number(v).toFixed(3)),

  /** IV in % */
  iv: (v) => (v == null || v === 0 ? '—' : Number(v).toFixed(1) + '%'),

  /** Price change with sign */
  chg: (v) => {
    if (v == null) return '—'
    const n = Number(v)
    return (n >= 0 ? '+' : '') + n.toFixed(2) + '%'
  },

  /** Strike price (no decimals if integer) */
  strike: (v) => {
    if (v == null) return '—'
    const n = Number(v)
    return Number.isInteger(n) ? String(n) : n.toFixed(1)
  },

  /** LTP / price with 2 dp */
  price: (v) => (v == null || v === 0 ? '—' : Number(v).toFixed(2)),

  /** Delta */
  delta: (v) => (v == null ? '—' : Number(v).toFixed(3)),

  /** Compact number with 2 sf */
  compact: (v) => {
    if (v == null) return '—'
    const n = Math.abs(Number(v))
    const s = Number(v) < 0 ? '-' : ''
    if (n >= 1e9) return s + (n / 1e9).toFixed(2) + 'B'
    if (n >= 1e6) return s + (n / 1e6).toFixed(2) + 'M'
    if (n >= 1e3) return s + (n / 1e3).toFixed(1) + 'K'
    return s + n.toFixed(0)
  },
}

/** Return CSS colour class for a numeric value */
export const colorClass = (v, invert = false) => {
  if (v == null) return 'neu'
  const positive = Number(v) >= 0
  if (invert) return positive ? 'neg' : 'pos'
  return positive ? 'pos' : 'neg'
}

/** OI interpretation → badge class */
export const interpClass = (interp) => {
  switch (interp) {
    case 'FRESH LONG':  return 'bull'
    case 'SHORT COVER': return 'bull'
    case 'FRESH SHORT': return 'bear'
    case 'LONG UNWIND': return 'bear'
    default:            return 'neutral'
  }
}

/** Direction → colour class */
export const dirClass = (dir) =>
  dir === 'BULLISH' ? 'pos' : dir === 'BEARISH' ? 'neg' : 'neu'
