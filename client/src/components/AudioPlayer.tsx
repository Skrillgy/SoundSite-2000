import { useEffect, useRef, useState } from 'react'
import type { Track } from '../types/Track'

type AudioPlayerProps = {
    track: Track
    queue?: Track[]
    onTrackChange?: (track: Track) => void
    autoPlayRequest?: number | null
    onSessionExpired?: () => void
    autoPlay?: boolean
}

function AudioPlayer({
    track,
    queue = [],
    onTrackChange,
    autoPlayRequest = null,
    onSessionExpired,
    autoPlay = false,
}: AudioPlayerProps) {
    const [audioError, setAudioError] = useState<string | null>(null)

    const audioErrorRequest = useRef<AbortController | null>(null)
    const audioRef = useRef<HTMLAudioElement | null>(null)
    const playAfterTrackChange = useRef(false)
    const lastAutoPlayRequest = useRef<number | null>(null)

    const currentIndex = queue.findIndex(
        (item) => item.id === track.id,
    )

    const canGoPrevious = Boolean(
        onTrackChange && currentIndex > 0,
    )

    const canGoNext = Boolean(
        onTrackChange &&
        currentIndex >= 0 &&
        currentIndex < queue.length - 1,
    )

    useEffect(() => {
        const audio = audioRef.current

         return () => {
            audioErrorRequest.current?.abort()
            audioErrorRequest.current = null
            lastAutoPlayRequest.current = null
            audio?.pause()
         }
        }, [])

    useEffect(() => {
        audioErrorRequest.current?.abort()
        audioErrorRequest.current = null

        const audio = audioRef.current

        if (!audio) return

        const requestedByApp =
            autoPlayRequest !== null &&
            autoPlayRequest !== lastAutoPlayRequest.current

        if (autoPlayRequest !== null) {
            lastAutoPlayRequest.current = autoPlayRequest
        }

        if (!playAfterTrackChange.current && !requestedByApp) return

        playAfterTrackChange.current = false

        audio.load()

        let cancelled = false

        void audio.play().catch((error: unknown) => {
            if (cancelled) return

            if (
                error instanceof DOMException &&
                error.name === 'AbortError'
            ) {
                return
            }

            setAudioError ('Не удалось начать воспроизведение трека')
        })

        return () => {
            cancelled = true
        }
    }, [track.id, autoPlayRequest])

    function selectTrack(index: number) {
        const nextTrack = queue[index]

        if (!nextTrack || !onTrackChange) return

        playAfterTrackChange.current = true
        onTrackChange(nextTrack)
    }

    function handleEnded() {
        if (canGoNext) {
            selectTrack(currentIndex + 1)
        }
    }

    async function handleAudioError(audioUrl: string) {
        if (audioErrorRequest.current) return

        const controller = new AbortController()
        audioErrorRequest.current = controller

        setAudioError(
            'Не удалось воспроизвести аудио. Проверьте подключение к серверу',
        )

        try {
            const response = await fetch(audioUrl, {
                headers: { Range: 'bytes=0-0' },
                credentials: 'include',
                signal: controller.signal,
            })

            if (controller.signal.aborted) return

            if (response.status === 401) {
                setAudioError(
                    'Для воспроизведения музыки необходимо войти в аккаунт',
                )

                onSessionExpired?.()
            }
        } catch {
            // При сбое проверочного запроса оставляем общую ошибку воспроизведения
        }
    }

    return (
        <div className="audio-player">
            <div className="audio-player-controls">
                <button
                    type="button"
                    disabled={!canGoPrevious}
                    onClick={() => selectTrack(currentIndex - 1)}
                >
                    Предыдущий
                </button>

                {track.audio_url ? (
                    <audio
                        ref={audioRef}
                        controls
                        autoPlay={autoPlay}
                        preload="metadata"
                        src={track.audio_url}
                        aria-label={`Воспроизведение: ${track.title}`}
                        onError={() =>
                            void handleAudioError(track.audio_url)
                        }
                        onEnded={handleEnded}
                        onCanPlay={() => {
                            audioErrorRequest.current?.abort()
                            audioErrorRequest.current = null
                            setAudioError(null)
                        }}
                    />
                ) : (
                    <p>Аудио для этого трека недоступно</p>
                )}

                <button
                    type="button"
                    disabled={!canGoNext}
                    onClick={() => selectTrack(currentIndex + 1)}
                >
                    Следующий
                </button>
            </div>

            {queue.length > 0 && currentIndex >= 0 && (
                <p>
                    Трек {currentIndex + 1} из {queue.length}
                </p>
            )}

            {audioError && (
                <p className="catalog-error" role="alert">
                    {audioError}
                </p>
            )}
        </div>
    )
}

export default AudioPlayer
