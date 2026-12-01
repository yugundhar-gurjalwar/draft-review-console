import { useCallback, useEffect, useState } from 'react'
import { fetchItems, fetchStats } from './api'
import QueueList from './components/QueueList'
import ReviewPanel from './components/ReviewPanel'
import type { Item, Stats } from './types'
import './App.css'

export default function App() {
  const [items, setItems] = useState<Item[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [selected, setSelected] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const [list, st] = await Promise.all([fetchItems(), fetchStats()])
      setItems(list)
      setStats(st)
      setSelected((cur) => cur ?? list[0]?.item_id ?? null)
      setError(null)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  return (
    <div className="app">
      <header>
        <h1>Draft Review Console</h1>
        <p className="muted">An LLM drafts the reply. A human approves, edits or rejects it.</p>
        {stats && (
          <p className="stats">
            Approved {stats.decisions_by_action.approve ?? 0} · Edited {stats.decisions_by_action.edit ?? 0} · Rejected{' '}
            {stats.decisions_by_action.reject ?? 0}
          </p>
        )}
      </header>
      {error && <p role="alert" className="error">Could not reach the API: {error}</p>}
      <main>
        <aside>
          <QueueList items={items} selectedId={selected} onSelect={setSelected} />
        </aside>
        <div>
          {selected !== null ? (
            <ReviewPanel key={selected} itemId={selected} reviewer="reviewer" onChanged={refresh} />
          ) : (
            <p className="muted">No items.</p>
          )}
        </div>
      </main>
    </div>
  )
}
