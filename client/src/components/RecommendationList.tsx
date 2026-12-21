import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
    getPopularRecommendations,
    getSimilarRecommendations,
} from '../api/recommendations'
import type { RecommendationItem } from '../api/recommendations'
import type { Track } from '../types/Track'

const PAGE_SIZE = 6

type RecommendationListProps = {
    variant: 'popular' | 'similar'
    trackId?: string
    onPlayTrack?: (track: Track, queue: Track[]) => void
}

export default function RecommendationList({
    variant,
    trackId,
    onPlayTrack,
}: RecommendationListProps) {
    const [items, setItems] = useState<RecommendationItem[]>([])
    const [total, setTotal] = useState(0)
    const [page, setPage] = useState(0)
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState(false)
    const [retryKey, setRetryKey] = useState(0)

    useEffect(() => {
        let cancelled = false

        async function loadRecommendations() {
            setLoading(true)
            setError(false)

            try {
                const result = variant === 'popular'
                    ? await getPopularRecommendations(
                        PAGE_SIZE,
                        page * PAGE_SIZE,
                    )
                    : await getSimilarRecommendations(
                        trackId!,
                        PAGE_SIZE,
                        page * PAGE_SIZE,
                    )

                if (!cancelled) {
                    setItems(result.items)
                    setTotal(result.total)
                }
            } catch {
                if (!cancelled) {
                    setItems([])
                    setTotal(0)
                    setError(true)
                }
            } finally {
                if (!cancelled) setLoading(false)
            }
        }

        void loadRecommendations()

        return () => {
            cancelled = true
        }
    }, [variant, trackId, page, retryKey])

    const title = variant === 'popular' ? 'Популярное' : 'Похожие треки'
    const queue = items
        .map((item) => item.track)
        .filter((track) => Boolean(track.audio_url))

    return (
        <section className="recommendations" aria-labelledby={`recommendations-${variant}`}>
            <h2 id={`recommendations-${variant}`}>{title}</h2>

            {loading && <p>Загрузка рекомендаций...</p>}

            {!loading && error && (
                <>
                    <p className="catalog-error" role="alert">
                        Не удалось загрузить рекомендации.
                    </p>
                    <button
                        type="button"
                        onClick={() => setRetryKey((value) => value + 1)}
                    >
                        Повторить загрузку рекомендаций
                    </button>
                </>
            )}

            {!loading && !error && items.length === 0 && (
                <p>
                    {variant === 'popular'
                        ? 'Популярные треки появятся после первых дослушиваний.'
                        : 'Похожих треков пока нет.'}
                </p>
            )}

            {!loading && !error && items.length > 0 && (
                <div className="track-grid recommendations-grid">
                    {items.map(({ track, score }) => (
                        <article className="track-card recommendation-card" key={track.id}>
                            <Link to={`/tracks/${encodeURIComponent(track.id)}`}>
                                <h3>{track.title}</h3>
                            </Link>
                            <p>{track.artist}</p>
                            <p>
                                {variant === 'popular'
                                    ? `Дослушиваний: ${score}`
                                    : `Баллы сходства: ${score}`}
                            </p>
                            <button
                                type="button"
                                disabled={!track.audio_url || !onPlayTrack}
                                onClick={() => onPlayTrack?.(track, queue)}
                                aria-label={`Слушать: ${track.title}`}
                            >
                                Воспроизвести
                            </button>
                        </article>
                    ))}
                </div>
            )}

            {!loading && !error && total > PAGE_SIZE && (
                <div className="catalog-pagination">
                    <button
                        type="button"
                        disabled={page === 0}
                        onClick={() => setPage((value) => value - 1)}
                    >
                        Назад
                    </button>
                    <span>
                        Страница {page + 1} из {Math.ceil(total / PAGE_SIZE)}
                    </span>
                    <button
                        type="button"
                        disabled={(page + 1) * PAGE_SIZE >= total}
                        onClick={() => setPage((value) => value + 1)}
                    >
                        Вперед
                    </button>
                </div>
            )}
        </section>
    )
}
