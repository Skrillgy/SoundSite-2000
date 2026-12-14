
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import type { Track } from '../types/Track'
import { getFavorites, removeFavorite } from '../api/favorites'
import { ApiClientError } from '../api/client'

const PAGE_SIZE = 20

type FavoritesProps = {
    accessToken: string
}

function TrackCover({ track }: { track: Track }) {
    const [imageFailed, setImageFailed] = useState(false)

    return (
        <div className="track-cover">
            {track.cover_url && !imageFailed ? (
                <img
                    src={track.cover_url}
                    alt={`Обложка: ${track.title}`}
                    loading="lazy"
                    onError={() => setImageFailed(true)}
                />
            ) : (
                '♪'
            )}
        </div>
    )
}

function Favorites({ accessToken }: FavoritesProps) {
    const [tracks, setTracks] = useState<Track[]>([])
    const [page, setPage] = useState(0)
    const [reloadKey, setReloadKey] = useState(0)
    const [total, setTotal] = useState(0)
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [removingId, setRemovingId] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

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
    }, [accessToken, page, reloadKey])

    function changePage(nextPage: number) {
        setIsLoading(true)
        setError(null)
        setTracks([])
        setPage(nextPage)
    }

    async function handleRemove(trackId: string) {
        if (removingId || isLoading) return

        setRemovingId(trackId)
        setError(null)

        try {
            await removeFavorite(trackId, accessToken)

            const nextPage =
                tracks.length === 1 && page > 0
                    ? page - 1
                    : page

            changePage(nextPage)
            setReloadKey((current) => current + 1)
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
                            state={{ queue: tracks.filter((item) => Boolean(item.audio_url)) }}
                        >
                            <TrackCover track={track} />

                            <h3>{track.title}</h3>
                            <p>{track.artist}</p>
                            <p>Жанр: {track.genre}</p>
                        </Link>

                        <button
                            type="button"
                            className="favorite-button"
                            disabled={isLoading || removingId !== null}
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
                        disabled={removingId !== null || page === 0}
                        onClick={() => changePage(page - 1)}
                    >
                        Назад
                    </button>

                    <span>
                        Страница {page + 1} из {Math.ceil(total / PAGE_SIZE)}
                    </span>

                    <button
                        type="button"
                        disabled={removingId !== null || (page + 1) * PAGE_SIZE >= total}
                        onClick={() => changePage(page + 1)}
                    >
                        Вперед
                    </button>
                </div>
            )}
        </section>
    )
}

export default Favorites