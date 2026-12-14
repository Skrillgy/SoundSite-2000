import { useEffect, useState } from 'react'
import { getListeningHistory } from '../api/history'
import type { HistoryItem } from '../api/history'

type ListeningHistoryProps = {
    accessToken: string
}

function formatDate(value: string) {
    return new Date(value).toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    })
}

function formatDuration(valueMs: number) {
    const totalSeconds = Math.floor(valueMs / 1000)
    const minutes = Math.floor(totalSeconds / 60)
    const seconds = totalSeconds % 60

    return `${minutes}:${String(seconds).padStart(2, '0')}`
}

function ListeningHistory({ accessToken }: ListeningHistoryProps) {
    const [items, setItems] = useState<HistoryItem[]>([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

        getListeningHistory(accessToken, 20, 0)
            .then((response) => {
                if (!cancelled) {
                    setItems(response.items)
                }
            })
            .catch((err: unknown) => {
                if (!cancelled) {
                    setError(
                        err instanceof Error
                            ? err.message
                            : 'Не удалось загрузить историю прослушивания',
                    )
                }
            })
            .finally(() => {
                if (!cancelled) {
                    setLoading(false)
                }
            })

        return () => {
            cancelled = true
        }
    }, [accessToken])

    if (loading) {
        return <p>Загрузка истории прослушивания...</p>
    }

    if (error) {
        return <p className="catalog-error" role="alert">{error}</p>
    }

    return (
        <section>
            <h1>История прослушивания</h1>

            {items.length === 0 ? (
                <p>История прослушивания пока пуста.</p>
            ) : (
                <ul>
                    {items.map((item) => (
                        <li key={item.playback_id}>
                            <div>
                                <strong>{item.track.title}</strong>
                                <p>{item.track.artist}</p>
                                <p>Начато: {formatDate(item.started_at)}</p>
                                <p>
                                    Прослушано: {formatDuration(item.listened_ms)}
                                </p>
                                <p>
                                    {item.is_completed
                                        ? 'Прослушано полностью'
                                        : 'Не завершено'}
                                </p>
                            </div>
                        </li>
                    ))}
                </ul>
            )}
        </section>
    )
}

export default ListeningHistory