import { useEffect, useState } from 'react'
import { Link, useParams, useLocation } from 'react-router'
import type { Track } from '../types/Track'
import { getTrackById } from '../api/tracks'
import { ApiClientError } from '../api/client'
import RecommendationList from '../components/RecommendationList'

function formatDuration(durationMs: number): string {
    const totalSeconds = Math.floor(durationMs / 1000)
    const minutes = Math.floor(totalSeconds / 60)
    const seconds = totalSeconds % 60

    return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

function TrackCover ({ track }: { track: Track }) {
    const [imageFailed, setImageFailed] = useState(false)

    return (
        <div className="track-cover">
            {track.cover_url && !imageFailed ? (
                <img
                    src={track.cover_url}
                    alt={`Обложка: ${track.title}`}
                    onError={() => setImageFailed(true)}
                />
            ) : (
                '♪'
            )}
        </div>
    )
}

type TrackDetailProps = {
    onSessionExpired?: () => void
    onPlayTrack?: (track: Track, queue: Track[]) => void
}

function TrackDetail({ onPlayTrack }: TrackDetailProps) {
    const { id } = useParams<{ id: string }>()
    const location = useLocation()

    const routeState = location.state as { queue?: Track[] } | null
    const queue = Array.isArray(routeState?.queue)
        ? routeState.queue
        : []

    if (!id) {
        return (
            <section className="track-detail">
                <Link to="/">Вернуться к каталогу</Link>
                <p className="catalog-error" role="alert">
                    Трек не найден
                </p>
            </section>
        )
    }

    return (
        <TrackDetailPage
            key={id}
            id={id}
            queue={queue}
            onPlayTrack={onPlayTrack}
        />
    )
}

function TrackDetailPage({
    id,
    queue,
    onPlayTrack,
}: {
    id: string
    queue: Track[]
    onPlayTrack?: (track: Track, queue: Track[]) => void
}) {
    const [track, setTrack] = useState<Track | null>(null)
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

        getTrackById(id)
        .then((result) => {
            if (!cancelled) {
                setTrack(result)
            }
        })
        .catch((err) => {
            if (!cancelled) {
                if (err instanceof ApiClientError && err.status === 404) {
                    setError('Трек не найден')
                } else {
                    setError('Не удалось загрузить информацию о треке')
                }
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
    }, [id])

    const playbackQueue =
        track && queue.some((item) => item.id === track.id)
            ? queue
            : track
                ? [track]
                : []

    return (
        <section className="track-detail">
            <Link to="/">Вернуться к каталогу</Link>

            {isLoading && <p>Загрузка трека...</p>}

            {error && (
                <p className="catalog-error" role="alert">
                    {error}
                </p>
            )}

            {!isLoading && !error && track && (
                <div className="track-detail-content">
                    <TrackCover key={track.id} track={track} />

                    <div className="track-detail-info">
                        <h2>{track.title}</h2>
                        <h3>{track.artist}</h3>

                        <p>Альбом: {track.album ?? 'Не указан'}</p>
                        <p>Жанр: {track.genre}</p>
                        <p>Длительность: {formatDuration(track.duration_ms)}</p>

                        <button
                            type="button"
                            disabled={!track.audio_url || !onPlayTrack}
                            onClick={() => onPlayTrack?.(track, playbackQueue)}
                        >
                            Воспроизвести
                        </button>

                        <p>Лицензия: {track.license}</p>

                        {track.license_url && (
                            <p>
                                <a href={track.license_url} target="_blank" rel="noopener noreferrer">
                                    Условия лицензии
                                </a>
                            </p>
                        )}

                        {track.source_url && (
                            <p>
                                <a href={track.source_url} target="_blank" rel="noopener noreferrer">
                                    Источник композиции
                                </a>
                            </p>
                        )}
                    </div>
                </div>
            )}

            {!isLoading && !error && track && (
                <RecommendationList
                    key={track.id}
                    variant="similar"
                    trackId={track.id}
                    onPlayTrack={onPlayTrack}
                />
            )}
        </section>
    )
}

export default TrackDetail