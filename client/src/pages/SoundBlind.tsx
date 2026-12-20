import { useEffect, useRef, useState } from 'react'
import { getNextSoundBlindTrack } from '../api/soundBlind'
import type { SoundBlindTrack } from '../api/soundBlind'
import { getTrackById } from '../api/tracks'
import { addFavorite } from '../api/favorites'
import { getMyPlaylists, addTrackToPlaylist } from '../api/playlists'
import type { Playlist } from '../types/Playlist'
import type { Track } from '../types/Track'
import { ApiClientError } from '../api/client'

type SoundBlindProps = {
    accessToken: string
    onStartTrack: (track: Track) => void
    onRevealTrack: (track: Track) => void
    onStopTrack: () => void
    onExit: () => void
}

export default function SoundBlind({
    accessToken,
    onStartTrack,
    onRevealTrack,
    onStopTrack,
    onExit,
}: SoundBlindProps) {
    const [track, setTrack] = useState<SoundBlindTrack | null>(null)
    const [trackDetails, setTrackDetails] = useState<Track | null>(null)
    const [revealed, setRevealed] = useState(false)
    const [loading, setLoading] = useState(true)
    const [busy, setBusy] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [nextError, setNextError] = useState<'retry' | 'restart' | null>(null)
    const [saveMessage, setSaveMessage] = useState<string | null>(null)
    const [playlists, setPlaylists] = useState<Playlist[] | null>(null)
    const [selectedPlaylistId, setSelectedPlaylistId] = useState('')

    const requestId = useRef(0)
    const lastExcludeTrackId = useRef<string | undefined>(undefined)

    async function loadNext(excludeTrackId?: string) {
        const currentRequest = ++requestId.current

        lastExcludeTrackId.current = excludeTrackId

        if (track) {
            onStopTrack()
        }

        setBusy(true)
        setError(null)
        setNextError(null)
        setSaveMessage(null)
        setPlaylists(null)
        setSelectedPlaylistId('')

        try {
            const result = await getNextSoundBlindTrack(
                accessToken,
                excludeTrackId,
            )

            if (currentRequest !== requestId.current) return

            const hiddenTrack: Track = {
                id: result.track_id,
                title: 'Скрытый трек',
                artist: 'Неизвестный исполнитель',
                album: null,
                genre: '',
                duration_ms: result.duration_ms,
                cover_url: null,
                audio_url: result.audio_url,
                license: '',
                license_url: '',
                source_url: '',
            }

            setTrack(result)
            setTrackDetails(null)
            setRevealed(false)
            onStartTrack(hiddenTrack)
        } catch (err) {
            if (currentRequest === requestId.current) {
                if (
                    err instanceof ApiClientError &&
                    err.status === 404 &&
                    err.code === 'SOUND_BLIND_NO_TRACKS'
                ) {
                    setError('Нет доступных композиций.')
                    setNextError(excludeTrackId ? 'restart' : 'retry')
                } else {
                    setError(
                        'Не удалось загрузить следующий трек. Попробуйте ещё раз.'
                    )
                    setNextError('retry')
                }
            }
        } finally {
            if (currentRequest === requestId.current) {
                setLoading(false)
                setBusy(false)
            }
        }
    }

    const initialLoad = useRef(loadNext)

    useEffect(() => {
        void initialLoad.current()

        return () => {
            requestId.current += 1
        }
    }, [])

    async function revealTrack() {
        if (!track || busy || revealed || nextError) return
        const currentRequest = requestId.current

        setBusy(true)
        setError(null)

        try {
            const details = await getTrackById(track.track_id)
            if (currentRequest !== requestId.current) return

            if (details.id !== track.track_id) {
                throw new Error('Получены данные другого трека')
            }

            setTrackDetails(details)
            setRevealed(true)
            onRevealTrack(details)
        } catch {
            if (currentRequest === requestId.current) {
                setError('Не удалось раскрыть информацию о треке. Попробуйте еще раз.')
            }
        } finally {
            if (currentRequest === requestId.current) setBusy(false)
        }
    }

    async function skipTrack() {
        if (!track || busy) return

        await loadNext(track.track_id)
    }

    async function saveFavorite() {
        if (!track || !revealed || busy || nextError) return

        const currentRequest = requestId.current

        setBusy(true)
        setError(null)
        setSaveMessage(null)

        try {
            await addFavorite(track.track_id, accessToken)

            if (currentRequest !== requestId.current) return

            setSaveMessage('Трек добавлен в избранное.')
        } catch {
            if (currentRequest === requestId.current) {
                setError('Не удалось добавить трек в избранное. Попробуйте ещё раз.')
            }
        } finally {
            if (currentRequest === requestId.current) {
                setBusy(false)
            }
        }
    }

    async function loadPlaylists() {
        if (!track || !revealed || busy || nextError) return

        const currentRequest = requestId.current

        setBusy(true)
        setError(null)
        setSaveMessage(null)
        setPlaylists(null)
        setSelectedPlaylistId('')

        try {
            const items: Playlist[] = []
            let offset = 0

            while (true) {
                const result = await getMyPlaylists(
                    100,
                    offset,
                    accessToken
                )

                if (currentRequest !== requestId.current) return

                items.push(...result.items)
                offset += result.items.length

                if (
                    offset >= result.total ||
                    result.items.length === 0
                ) {
                    break
                }
            }

            setPlaylists(items)
        } catch {
            if (currentRequest === requestId.current) {
                setError(
                    'Не удалось загрузить список плейлистов. Попробуйте ещё раз.'
                )
            }
        } finally {
            if (currentRequest === requestId.current) {
                setBusy(false)
            }
        }
    }

    async function saveToPlaylist() {
        if (
            !track ||
            !revealed ||
            !selectedPlaylistId ||
            busy ||
            nextError
        ) return

        const currentRequest = requestId.current

        setBusy(true)
        setError(null)
        setSaveMessage(null)

        try {
            await addTrackToPlaylist(
                selectedPlaylistId,
                { track_id: track.track_id },
                accessToken
            )

            if (currentRequest !== requestId.current) return

            setSaveMessage('Трек добавлен в плейлист.')
        } catch (err) {
            if (currentRequest !== requestId.current) return

            if (
                err instanceof ApiClientError &&
                err.status === 409 &&
                err.code === 'TRACK_ALREADY_IN_PLAYLIST'
            ) {
                setError('Этот трек уже есть в выбранном плейлисте.')
            } else {
                setError(
                    'Не удалось добавить трек в плейлист. Попробуйте ещё раз.'
                )
            }
        } finally {
            if (currentRequest === requestId.current) {
                setBusy(false)
            }
        }
    }

    return (
        <main className="sound-blind-page">
            <h1>Sound Blind</h1>
            <button type="button" onClick={onExit}>
                Выйти из Sound Blind
            </button>

            <p>
                Открывай новую музыку вслепую. Слушай, раскрывай
                и сохраняй понравившиеся треки.
            </p>

            {loading && !track && (
                <p>Загружаем случайный трек...</p>
            )}

            {error && (
                <>
                    <p className="catalog-error" role="alert">
                        {error}
                    </p>

                    {nextError && (
                        <button
                            type="button"
                            className="sound-blind-retry"
                            disabled={busy}
                            onClick={() =>
                                void loadNext(
                                    nextError === 'restart'
                                        ? undefined
                                        : lastExcludeTrackId.current,
                                )
                            }
                        >
                            {nextError === 'restart'
                                ? 'Начать заново'
                                : 'Повторить'}
                        </button>
                    )}
                </>
            )}

            {track && (
                <>
                    <div className="sound-blind-card">
                        <button
                            type="button"
                            className="sound-blind-action sound-blind-action--left"
                            title={revealed ? 'Не интересно' : 'Не нравится'}
                            aria-label={revealed ? 'Не интересно' : 'Не нравится'}
                            disabled={busy}
                            onClick={skipTrack}
                        >
                            {revealed ? <span className="sound-blind-heart sound-blind-heart--broken">💔</span> : '‹'}
                        </button>

                        <div className="sound-blind-content">
                            <div className={`sound-blind-cover ${revealed ? 'sound-blind-cover--revealed' : ''}`}>
                                {revealed && trackDetails?.cover_url ? (
                                    <img
                                        src={trackDetails.cover_url}
                                        alt={`Обложка: ${trackDetails.title}`}
                                    />
                                ) : (
                                    <div className="sound-blind-cover-placeholder">
                                        {revealed ? '♪' : '♪'}
                                    </div>
                                )}
                            </div>

                            {revealed && trackDetails ? (
                                <div className="sound-blind-details">
                                    <p><strong>{trackDetails.title}</strong></p>
                                    <p>{trackDetails.artist}</p>
                                    <p>Жанр: {trackDetails.genre || 'Не указан'}</p>
                                    <p>Альбом: {trackDetails.album || 'Не указан'}</p>
                                </div>
                            ) : (
                                <div className="sound-blind-details sound-blind-details--hidden">
                                    <span />
                                    <span />
                                    <span />
                                    <span />
                                </div>
                            )}
                        </div>

                        <button
                            type="button"
                            className="sound-blind-action sound-blind-action--right"
                            title={revealed ? 'Добавить в избранное' : 'Раскрыть трек'}
                            aria-label={revealed ? 'Добавить в избранное' : 'Раскрыть трек'}
                            disabled={busy || nextError !== null}
                            onClick={revealed ? saveFavorite : revealTrack}
                        >
                            {revealed ? '♥' : '›'}
                        </button>
                    </div>

                    {revealed && trackDetails && !nextError && (
                        <div className="sound-blind-playlist">
                            <button
                                type="button"
                                disabled={busy}
                                onClick={loadPlaylists}
                            >
                                Добавить в плейлист
                            </button>

                            {playlists !== null && (
                                <>
                                    {playlists.length === 0 ? (
                                        <p>У вас пока нет плейлистов.</p>
                                    ) : (
                                        <>
                                            <select
                                                aria-label="Выберите плейлист"
                                                value={selectedPlaylistId}
                                                disabled={busy}
                                                onChange={(event) =>
                                                    setSelectedPlaylistId(
                                                        event.target.value
                                                    )
                                                }
                                            >
                                                <option value="">
                                                    Выберите плейлист
                                                </option>

                                                {playlists.map((playlist) => (
                                                    <option
                                                        key={playlist.id}
                                                        value={playlist.id}
                                                    >
                                                        {playlist.name}
                                                    </option>
                                                ))}
                                            </select>

                                            <button
                                                type="button"
                                                disabled={busy || !selectedPlaylistId}
                                                onClick={saveToPlaylist}
                                            >
                                                Сохранить
                                            </button>
                                        </>
                                    )}
                                </>
                            )}
                        </div>
                    )}

                    {revealed && trackDetails && (
                        <button
                            type="button"
                            className="sound-blind-next"
                            disabled={busy || nextError !== null}
                            onClick={skipTrack}
                        >
                            Следующий трек
                        </button>
                    )}

                    {saveMessage && (
                        <p className="sound-blind-success" role="status">
                            {saveMessage}
                        </p>
                    )}

                    {busy && <p>Подождите...</p>}
                </>
            )}
        </main>
    )
}
