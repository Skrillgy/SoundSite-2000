
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import type { Track } from '../types/Track'
import { getFavorites, removeFavorite } from '../api/favorites'
import { ApiClientError } from '../api/client'

const PAGE_SIZE = 20

type FavoritesProps = {
    accessToken: string
}

function Favorites({ accessToken }: FavoritesProps) {
    const [tracks, setTracks] = useState<Track[]>([])
    const [page, setPage] = useState(0)
    const [total, setTotal] = useState(0)
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [removingId, setRemovingId] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

        setIsLoading(true)
        setError(null)

        getFavorites(PAGE_SIZE, page * PAGE_SIZE, accessToken)
            .then((result) => {
                if (!cancelled) {
                    setTracks(result.items)
                    setTotal(result.total)
                }
            })
            .catch((error) => {
                if (!cancelled) {
                    setError(
                        error instanceof ApiClientError
                            ? error.message
                            : 'Не удалось загрузить избранное',
                    )
                }
            })
            .finally(() => {
                if (!cancelled) {
                    setIsLoading(false)
                }
            })

        return () => {
            cancelled = true
        }
    }, [accessToken, page])

    async function handleRemove(trackId: string) {
        if (removingId) return

        setRemovingId(trackId)
        setError(null)

        try {
            await removeFavorite(trackId, accessToken)

            const nextTotal = total - 1
            setTotal(nextTotal)

            if (tracks.length === 1 && page > 0) {
                setPage((current) => current - 1)
            } else {
                setTracks((current) =>
                    current.filter((track) => track.id !== trackId),
                )
            }
        } catch (error) {
            setError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось удалить трек из избранного',
            )
        } finally {
            setRemovingId(null)
        }
    }

    return (
        <section>
            <h2>Избранное</h2>

            {isLoading && <p>Загрузка избранного...</p>}

            {error && (
                <p className="catalog-error" role="alert">
                    {error}
                </p>
            )}

            {!isLoading && !error && tracks.length === 0 && (
                <p>В избранном пока нет треков</p>
            )}

            <div className="track-grid">
                {tracks.map((track) => (
                    <article className="track-card" key={track.id}>
                        <Link
                            className="track-card-link"
                            to={`/tracks/${encodeURIComponent(track.id)}`}
                        >
                            <div className="track-cover">
                                {track.cover_url ? (
                                    <img
                                        src={track.cover_url}
                                        alt={`Обложка: ${track.title}`}
                                    />
                                ) : (
                                    '♫'
                                )}
                            </div>

                            <h3>{track.title}</h3>
                            <p>{track.artist}</p>
                            <p>Жанр: {track.genre}</p>
                        </Link>

                        <button
                            type="button"
                            className="favorite-button"
                            disabled={removingId === track.id}
                            onClick={() => handleRemove(track.id)}
                        >
                            {removingId === track.id
                                ? 'Удаление...'
                                : '♥ Убрать из избранного'}
                        </button>
                    </article>
                ))}
            </div>

            {!isLoading && total > PAGE_SIZE && (
                <div className="catalog-pagination">
                    <button
                        type="button"
                        disabled={page === 0}
                        onClick={() => setPage((current) => current - 1)}
                    >
                        Назад
                    </button>

                    <span>
                        Страница {page + 1} из {Math.ceil(total / PAGE_SIZE)}
                    </span>

                    <button
                        type="button"
                        disabled={(page + 1) * PAGE_SIZE >= total}
                        onClick={() => setPage((current) => current + 1)}
                    >
                        Вперед
                    </button>
                </div>
            )}
        </section>
    )
}

export default Favorites