import { useEffect, useRef, useState } from 'react'
import type { Track } from '../types/Track'
import { sendListeningEvent } from '../api/listening'

type AudioPlayerProps = {
    track: Track
    queue?: Track[]
    accessToken?: string
    onTrackChange?: (track: Track) => void
    autoPlayRequest?: number | null
    onSessionExpired?: () => void
    autoPlay?: boolean
}

function AudioPlayer({
    track,
    queue = [],
    accessToken,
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
    const playbackIdRef = useRef<string | null>(null)
    const sequenceRef = useRef(0)
    const eventQueueRef = useRef<Promise<void>>(Promise.resolve())
    const listenedMsRef = useRef(0)
    const lastPositionMsRef = useRef(0)
    const lastProgressSentMsRef = useRef(0)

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

    function handlePlay() {
        const audio = audioRef.current
        if (!accessToken || !audio) return

        lastPositionMsRef.current = audio.currentTime * 1000

        if (playbackIdRef.current) return

        const playbackId = crypto.randomUUID()
        playbackIdRef.current = playbackId
        sequenceRef.current = 0
        listenedMsRef.current = 0
        lastProgressSentMsRef.current = 0

        const event = {
            event_id: crypto.randomUUID(),
            playback_id: playbackId,
            track_id: track.id,
            type: 'start' as const,
            sequence: 0,
            position_ms: 0,
            listened_ms: 0,
        }

        eventQueueRef.current = eventQueueRef.current.then(async () => {
            await sendListeningEvent(event, accessToken)
            sequenceRef.current = 1
        }).catch((error: unknown) => {
            console.error('Не удалось отправить событие начала прослушивания:', error)
            playbackIdRef.current = null
        })
    }

            function handleTimeUpdate() {
        const audio = audioRef.current
        const playbackId = playbackIdRef.current

        if (!audio || !playbackId || !accessToken) return

        const positionMs = Math.floor(audio.currentTime * 1000)
        const previousPositionMs = lastPositionMsRef.current
        const difference = positionMs - previousPositionMs

        if (difference > 0 && difference <= 5000) {
            listenedMsRef.current += difference
        }

        lastPositionMsRef.current = positionMs

        if (listenedMsRef.current - lastProgressSentMsRef.current < 10000) {
            return
        }

        const event = {
            event_id: crypto.randomUUID(),
            playback_id: playbackId,
            track_id: track.id,
            type: 'progress' as const,
            sequence: 0,
            position_ms: positionMs,
            listened_ms: listenedMsRef.current,
        }

        lastProgressSentMsRef.current = listenedMsRef.current

        eventQueueRef.current = eventQueueRef.current.then(async () => {
            event.sequence = sequenceRef.current
            await sendListeningEvent(event, accessToken)
            sequenceRef.current += 1
        }).catch((error: unknown) => {
            console.error('Не удалось отправить прогресс прослушивания:', error)
        })
    }

        function selectTrack(index: number) {
        const nextTrack = queue[index]

        if (!nextTrack || !onTrackChange) return

        const playbackId = playbackIdRef.current

        if (playbackId && accessToken) {
            const audio = audioRef.current

            const event = {
                event_id: crypto.randomUUID(),
                playback_id: playbackId,
                track_id: track.id,
                type: 'stop' as const,
                sequence: 0,
                position_ms: Math.floor((audio?.currentTime ?? 0) * 1000),
                listened_ms: listenedMsRef.current,
            }

            playbackIdRef.current = null

            eventQueueRef.current = eventQueueRef.current.then(async () => {
                event.sequence = sequenceRef.current
                await sendListeningEvent(event, accessToken)
                sequenceRef.current += 1
            }).catch((error: unknown) => {
                console.error('Не удалось отправить событие остановки прослушивания:', error)
            })
        }

        playAfterTrackChange.current = true
        onTrackChange(nextTrack)
    }

        function handleEnded() {
        const playbackId = playbackIdRef.current
        const audio = audioRef.current

        if (playbackId && accessToken && audio) {
            const durationMs = Math.floor(audio.duration * 1000)
            const isCompleted =
                durationMs > 0 &&
                listenedMsRef.current * 5 >= durationMs * 4

            const event = {
                event_id: crypto.randomUUID(),
                playback_id: playbackId,
                track_id: track.id,
                type: isCompleted ? 'completed' as const : 'stop' as const,
                sequence: 0,
                position_ms: Math.floor(audio.currentTime * 1000),
                listened_ms: listenedMsRef.current,
            }

            playbackIdRef.current = null

            eventQueueRef.current = eventQueueRef.current.then(async () => {
                event.sequence = sequenceRef.current
                await sendListeningEvent(event, accessToken)
                sequenceRef.current += 1
            }).catch((error: unknown) => {
                console.error('Не удалось отправить событие завершения прослушивания:', error)
            })
        }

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
                        onTimeUpdate={handleTimeUpdate}
                        preload="metadata"
                        src={track.audio_url}
                        aria-label={`Воспроизведение: ${track.title}`}
                        onPlay={handlePlay}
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
