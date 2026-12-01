import type { Item } from '../types'

interface Props {
  items: Item[]
  selectedId: number | null
  onSelect: (id: number) => void
}

export default function QueueList({ items, selectedId, onSelect }: Props) {
  return (
    <ul className="queue" aria-label="Review queue">
      {items.map((item) => (
        <li key={item.item_id}>
          <button
            className={`queue-item ${item.item_id === selectedId ? 'selected' : ''}`}
            onClick={() => onSelect(item.item_id)}
          >
            <span className="queue-title">{item.title}</span>
            <span className="queue-meta">
              <span className={`badge status-${item.status}`}>{item.status}</span>
              {item.priority === 'urgent' && <span className="badge urgent">urgent</span>}
              <span className="category">{item.category.replace('_', ' ')}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
