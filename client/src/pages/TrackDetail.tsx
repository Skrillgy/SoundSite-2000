import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import type { Track } from '../types/Track'
import { getTrackById } from '../api/tracks'
import { ApiClientError } from '../api/client'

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
}

function TrackDetail({ onSessionExpired }: TrackDetailProps) {
    const { id } = useParams<{ id: string }>()

    if (!id) {
        return (
            <section className="track-detail">
                <Link to="/">Вернуться к каталогу</Link>
                <p className="catalog-error" role="alert">Трек не найден</p>
            </section>
        )
    }

    return <TrackDetailPage key={id} id={id} onSessionExpired={onSessionExpired} />
}

function TrackDetailPage({
    id,
    onSessionExpired,
}: {
    id: string
    onSessionExpired?: () => void
}) {
    const [track, setTrack] = useState<Track | null>(null)
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [audioError, setAudioError] = useState<string | null>(null)
    const audioErrorRequest = useRef<AbortController | null>(null)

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
            audioErrorRequest.current?.abort()
            audioErrorRequest.current = null
        }
    }, [id])

    async function handleAudioError(audioUrl: string) {
        if(audioErrorRequest.current) return

        const controller = new AbortController
        audioErrorRequest.current = controller
        setAudioError('Не удалось воспроизвести аудио. Проверьте подключение к серверу')

        try {
            const response = await fetch(audioUrl, {
                headers: {Range: 'bytes=0-0'},
                credentials: 'include',
                signal: controller.signal
            })

            if (controller.signal.aborted) return

            if (response.status === 401){
                setAudioError('Для воспроизведения музыки необходимо войти в аккаунт')
                onSessionExpired?.()
            }
        } catch {
            // При сбое проверочного запроса оставляем общую ошибку воспроизведения
        }
    }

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

                        {track.audio_url ? (
                            <audio
                                controls
                                preload="metadata"
                                src={track.audio_url}
                                aria-label={`Воспроизведение: ${track.title}`}
                                onError={() => void handleAudioError(track.audio_url)}
                                onCanPlay={() => {
                                    audioErrorRequest.current?.abort()
                                    audioErrorRequest.current = null
                                    setAudioError(null)
                                }}
                            />
                        ) : (
                            <p>Аудио для этого трека недоступно</p>
                        )}

                        {audioError && (
                            <p className="catalog-error" role="alert">
                                {audioError}
                            </p>
                        )}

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
        </section>
    )
}

export default TrackDetail