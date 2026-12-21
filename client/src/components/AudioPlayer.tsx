import type { ListeningEventType } from '../api/listening'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { Track } from '../types/Track'
import { sendListeningEvent } from '../api/listening'
import { createUuid } from '../utils/uuid'

type PlaybackSession = {
    id: string
    trackId: string
    durationMs: number
    nextSequence: number
    listenedMs: number
    lastPositionMs: number
    lastProgressSentMs: number
    isPlaying: boolean
    isSeeking: boolean
}

function updatePlaybackPosition(session: PlaybackSession, positionMs: number) {
    const position = Math.min(positionMs, session.durationMs)
    const difference = position - session.lastPositionMs
    if (session.isPlaying && !session.isSeeking && difference > 0) {
        session.listenedMs += difference
    }
    session.lastPositionMs = position
}

type AudioPlayerProps = {
    track: Track
    queue?: Track[]
    accessToken?: string
    onTrackChange?: (track: Track) => void
    autoPlayRequest?: number | null
    onSessionExpired?: () => void
    autoPlay?: boolean
    blindMode?: boolean
    stopRequest?: number
    selectionId?: number
    suspended?: boolean
}

function AudioPlayer({
    track,
    queue = [],
    accessToken,
    onTrackChange,
    autoPlayRequest = null,
    onSessionExpired,
    autoPlay = false,
    blindMode = false,
    stopRequest = 0,
    selectionId = 0,
    suspended = false,
}: AudioPlayerProps) {
    const [audioError, setAudioError] = useState<string | null>(null)

    const audioErrorRequest = useRef<AbortController | null>(null)
    const audioRef = useRef<HTMLAudioElement | null>(null)
    const playAfterTrackChange = useRef(false)
    const lastAutoPlayRequest = useRef<number | null>(null)
    const lastStopRequest = useRef(stopRequest)
    const lastSelectionId = useRef(selectionId)
    const playbackRef = useRef<PlaybackSession | null>(null)
    const latestAccessTokenRef = useRef(accessToken)
    const lastKnownAccessTokenRef = useRef(accessToken)
    const eventQueueRef = useRef<Promise<void>>(Promise.resolve())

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

    const enqueueListeningEvent = useCallback((
        session: PlaybackSession,
        type: ListeningEventType,
        positionMs: number,
        finalAccessToken?: string,
    ) => {
        const event = {
            event_id: createUuid(),
            playback_id: session.id,
            track_id: session.trackId,
            type,
            sequence: 0,
            position_ms: positionMs,
            listened_ms: type === 'start' ? 0 : session.listenedMs,
        }

        eventQueueRef.current = eventQueueRef.current
            .then(async () => {
                if (type !== 'start' && session.nextSequence === 0) return

                event.sequence = session.nextSequence

                const token = finalAccessToken
                    ?? latestAccessTokenRef.current
                    ?? lastKnownAccessTokenRef.current

                if (!token) return

                await sendListeningEvent(event, token)
                session.nextSequence += 1
            })
            .catch((error: unknown) => {
                if (type === 'start' && playbackRef.current === session) {
                    playbackRef.current = null
                }
                console.error(`Не удалось отправить событие ${type}:`, error)
            })
    }, [])

    const finishPlayback = useCallback((
        session: PlaybackSession,
        positionMs = session.lastPositionMs,
        preserveAccessToken = false,
    ) => {
        if (playbackRef.current !== session) return

        if (audioRef.current?.seeking) session.isSeeking = true
        updatePlaybackPosition(session, positionMs)

        const type =
            5 * session.listenedMs >= 4 * session.durationMs
                ? 'completed'
                : 'stop'

        playbackRef.current = null

        enqueueListeningEvent(
            session,
            type,
            session.lastPositionMs,
            preserveAccessToken ? latestAccessTokenRef.current : undefined,
        )
    }, [enqueueListeningEvent])

    useEffect(() => {
        const mountedAudio = audioRef.current

        return () => {
            const audio = mountedAudio
            const session = playbackRef.current

            if (session) {
                const positionMs = audio
                    ? Math.floor(audio.currentTime * 1000)
                    : session.lastPositionMs

                finishPlayback(session, positionMs, true)
            }

            audioErrorRequest.current?.abort()
            audioErrorRequest.current = null
            lastAutoPlayRequest.current = null
            audio?.pause()
        }
    }, [finishPlayback])

    useEffect(() => {
        if (stopRequest === lastStopRequest.current) return

        lastStopRequest.current = stopRequest

        const audio = audioRef.current
        const session = playbackRef.current

        if (session) {
            const positionMs = audio && session.trackId === track.id
                ? Math.floor(audio.currentTime * 1000)
                : session.lastPositionMs

            finishPlayback(session, positionMs)
        }

        if (audio) {
            audio.pause()
            audio.currentTime = 0
        }

        playAfterTrackChange.current = false
    }, [stopRequest, track.id, finishPlayback])

    useEffect(() => {
        const session = playbackRef.current
        const selectionChanged = lastSelectionId.current !== selectionId
        lastSelectionId.current = selectionId

        if (session && (session.trackId !== track.id || selectionChanged)) {
            finishPlayback(session)
        }
        if (selectionChanged && audioRef.current) {
            audioRef.current.pause()
            audioRef.current.currentTime = 0
        }
    }, [track.id, selectionId, finishPlayback])

    useEffect(() => {
        audioErrorRequest.current?.abort()
        audioErrorRequest.current = null

        const audio = audioRef.current
        if (!audio || suspended) return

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
            if (error instanceof DOMException && error.name === 'AbortError') return
            setAudioError('Не удалось начать воспроизведение трека')
        })

        return () => {
            cancelled = true
        }
    }, [track.id, autoPlayRequest, suspended])

    useEffect(() => {
        latestAccessTokenRef.current = accessToken

        if (accessToken) {
            lastKnownAccessTokenRef.current = accessToken
        }

        return () => {
            latestAccessTokenRef.current = undefined
        }
    }, [accessToken])

    function handlePlay() {
        const audio = audioRef.current

        if (!audio) return

        if (suspended) {
            audio.pause()
            return
        }

        if (!accessToken) return

        const positionMs = Math.min(Math.floor(audio.currentTime * 1000), track.duration_ms)
        const previousSession = playbackRef.current

        if (previousSession?.trackId === track.id) {
            previousSession.lastPositionMs = positionMs
            previousSession.isPlaying = true
            return
        }

        if (previousSession) {
            finishPlayback(previousSession)
        }

        const session: PlaybackSession = {
            id: createUuid(),
            trackId: track.id,
            durationMs: track.duration_ms,
            nextSequence: 0,
            listenedMs: 0,
            lastPositionMs: positionMs,
            lastProgressSentMs: 0,
            isPlaying: true,
            isSeeking: false,
        }

        playbackRef.current = session
        enqueueListeningEvent(session, 'start', 0)
    }

    function handleTimeUpdate() {
        const audio = audioRef.current
        const session = playbackRef.current
        if (!audio || !session || session.trackId !== track.id) return

        const positionMs = Math.min(Math.floor(audio.currentTime * 1000), session.durationMs)
        if (audio.seeking) {
            session.lastPositionMs = positionMs
        } else {
            updatePlaybackPosition(session, positionMs)
        }

        if (session.listenedMs - session.lastProgressSentMs < 10000) return

        session.lastProgressSentMs = session.listenedMs
        enqueueListeningEvent(session, 'progress', positionMs)
    }

    function handlePause() {
        handleTimeUpdate()
        const session = playbackRef.current
        if (session) {
            session.isPlaying = false
        }
    }

    function handleSeek(isSeeking: boolean) {
        const session = playbackRef.current
        const audio = audioRef.current
        if (!session || !audio) return
        session.isSeeking = isSeeking
        session.lastPositionMs = Math.min(Math.floor(audio.currentTime * 1000), session.durationMs)
    }

    function selectTrack(index: number) {
        const nextTrack = queue[index]
        if (!nextTrack || !onTrackChange) return

        const session = playbackRef.current
        const audio = audioRef.current

        if (session?.trackId === track.id) {
            const positionMs = audio
                ? Math.floor(audio.currentTime * 1000)
                : session.lastPositionMs
            finishPlayback(session, positionMs)
        }

        playAfterTrackChange.current = true
        onTrackChange(nextTrack)
    }

    function handleEnded() {
        handleTimeUpdate()
        const session = playbackRef.current
        const audio = audioRef.current

        if (session?.trackId === track.id && audio) {
            finishPlayback(session, Math.floor(audio.currentTime * 1000))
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
                        aria-label={
                            blindMode
                                ? 'Воспроизведение скрытого трека'
                                : `Воспроизведение: ${track.title}`
                        }
                        onPlaying={handlePlay}
                        onPause={handlePause}
                        onWaiting={handlePause}
                        onSeeking={() => handleSeek(true)}
                        onSeeked={() => handleSeek(false)}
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
