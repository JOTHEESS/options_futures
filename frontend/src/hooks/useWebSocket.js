import { useCallback, useEffect, useRef, useState } from 'react'

const WS_URL     = import.meta.env.VITE_WS_URL || `ws://${window.location.hostname}:6969/ws`
const RECONNECT_MS = 2500
const MAX_RETRIES  = 20

/**
 * Reconnecting WebSocket hook.
 *
 * Returns { data, status, send }
 *   data   — last parsed JSON message
 *   status — 'connecting' | 'open' | 'closed'
 *   send   — (object) => void  — send a JSON message
 */
export function useWebSocket() {
  const [data,   setData]   = useState(null)
  const [status, setStatus] = useState('connecting')

  const wsRef      = useRef(null)
  const retries    = useRef(0)
  const timerRef   = useRef(null)
  const unmounted  = useRef(false)

  const connect = useCallback(() => {
    if (unmounted.current) return
    setStatus('connecting')

    const ws = new WebSocket(WS_URL)
    wsRef.current = ws

    ws.onopen = () => {
      retries.current = 0
      setStatus('open')
    }

    ws.onmessage = (ev) => {
      try {
        setData(JSON.parse(ev.data))
      } catch { /* ignore malformed */ }
    }

    ws.onclose = () => {
      if (unmounted.current) return
      setStatus('closed')
      if (retries.current < MAX_RETRIES) {
        retries.current++
        timerRef.current = setTimeout(connect, RECONNECT_MS)
      }
    }

    ws.onerror = () => { ws.close() }
  }, [])

  useEffect(() => {
    unmounted.current = false
    connect()
    return () => {
      unmounted.current = true
      clearTimeout(timerRef.current)
      wsRef.current?.close()
    }
  }, [connect])

  const send = useCallback((obj) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(obj))
    }
  }, [])

  return { data, status, send }
}
