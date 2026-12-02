import { useEffect, useRef, useState } from 'react'
import type { Track } from '../types/Track'

type AudioPlayerProps = {
    track: Track
    onSessionExpired?: () => void
    autoPlay?: boolean
}

function AudioPlayer({
    track,
    onSessionExpired,
    autoPlay = false,
}: AudioPlayerProps) {
    const [audioError, setAudioError] = useState<string | null>(null)

    const audioErrorRequest = useRef<AbortController | null>(null)

    useEffect(() => {
        return () => {
            audioErrorRequest.current?.abort()
            audioErrorRequest.current = null
        }
    }, [])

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
            // Если сбой проверочного запроса,
            // то оставляем общую ошибку воспроизведения
        }
    }

    return (
        <div className="audio-player">
            {track.audio_url ? (
                <audio
                    controls
                    autoPlay={autoPlay}
                    preload="metadata"
                    src={track.audio_url}
                    aria-label={`Воспроизведение: ${track.title}`}
                    onError={() =>
                        void handleAudioError(track.audio_url)
                    }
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
        </div>
    )
}

export default AudioPlayer
