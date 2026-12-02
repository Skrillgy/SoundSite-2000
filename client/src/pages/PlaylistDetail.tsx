import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams, useNavigate } from 'react-router'
import {
    getPlaylistById,
    getPlaylistTracks,
    updatePlaylist,
    deletePlaylist,
    addTrackToPlaylist,
    removeTrackFromPlaylist,
    updatePlaylistTrackOrder,
} from '../api/playlists'
import { apiRequest, ApiClientError } from '../api/client'
import type { Playlist, PlaylistTrack } from '../types/Playlist'
import type { UserResponse } from '../types/Auth'
import PlaylistTrackPicker from './PlaylistTrackPicker'
import AudioPlayer from '../components/AudioPlayer'

const PAGE_SIZE = 100

type PlaylistDetailProps = {
    accessToken?: string
    onSessionExpired?: () => void
}

async function loadPlaylistTracks(
    playlistId: string,
    accessToken?: string,
): Promise<PlaylistTrack[]> {
    const tracks: PlaylistTrack[] = []

    while (true) {
        const result = await getPlaylistTracks(
            playlistId,
            PAGE_SIZE,
            tracks.length,
            accessToken,
        )

        tracks.push(...result.items)

        if (tracks.length >= result.total || result.items.length === 0) {
            return tracks
        }
    }
}

function PlaylistDetail({
    accessToken,
    onSessionExpired,
}: PlaylistDetailProps) {
    const { id } = useParams<{ id: string }>()

    if (!id) {
        return (
            <section className="track-detail playlist-detail">
                <Link to="/">Вернуться к каталогу</Link>
                <p className="catalog-error" role="alert">
                    Плейлист недоступен
                </p>
            </section>
        )
    }

    return (
        <PlaylistDetailPage
            key={`${id}:${accessToken ?? ''}`}
            id={id}
            accessToken={accessToken}
            onSessionExpired={onSessionExpired}
        />
    )
}

function PlaylistDetailPage({
    id,
    accessToken,
    onSessionExpired,
}: PlaylistDetailProps & { id: string }) {
    const [playlist, setPlaylist] = useState<Playlist | null>(null)
    const [tracks, setTracks] = useState<PlaylistTrack[]>([])
    const [selectedTrackId, setSelectedTrackId] = useState<string | null>(null)
    const [userId, setUserId] = useState<string | null>(null)

    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)
    const [reloadKey, setReloadKey] = useState(0)

    const navigate = useNavigate()

    const isMounted = useRef(true)

    useEffect(() => {
        isMounted.current = true

        return () => {
            isMounted.current = false
        }
    }, [])

    const [name, setName] = useState('')
    const [isPublic, setIsPublic] = useState(false)
    const [isSaving, setIsSaving] = useState(false)
    const [isDeleting, setIsDeleting] = useState(false)
    const [actionError, setActionError] = useState<string | null>(null)
    const [actionMessage, setActionMessage] = useState<string | null>(null)

    const [isTrackAction, setIsTrackAction] = useState(false)
    const [trackError, setTrackError] = useState<string | null>(null)
    const [trackMessage, setTrackMessage] = useState<string | null>(null)

    const isBusy = isSaving || isDeleting || isTrackAction

    const isOwner = Boolean(
        accessToken && playlist && userId === playlist.owner_id,
    )

    const selectedTrack = tracks.find(
        ({ track }) => track.id === selectedTrackId,
    )?.track

    useEffect(() => {
        let cancelled = false

        async function loadPlaylist() {
            try {
                const result = await getPlaylistById(id, accessToken)

                const [playlistTracks, user] = await Promise.all([
                    loadPlaylistTracks(id, accessToken),
                    accessToken
                        ? apiRequest<UserResponse>('/users/me', {
                            token: accessToken,
                        })
                        : Promise.resolve(null),
                ])

                if (!cancelled) {
                    setPlaylist(result)
                    setTracks(playlistTracks)
                    setUserId(user?.id ?? null)
                    setName(result.name)
                    setIsPublic(result.is_public)
                }
            } catch (error) {
                if (!cancelled) {
                    setError(
                        error instanceof ApiClientError &&
                        error.status === 404
                            ? 'Плейлист недоступен'
                            : 'Не удалось загрузить плейлист'
                    )
                }
            } finally {
                if (!cancelled) {
                    setIsLoading(false)
                }
            }
        }

        void loadPlaylist()

        return () => {
            cancelled = true
        }
    }, [id, accessToken, reloadKey])

    function reloadPlaylist() {
        setIsLoading(true)
        setError(null)
        setReloadKey((value) => value + 1)
    }

    async function handleUpdate(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()

        if (!accessToken || !isOwner || isBusy) return

        setActionError(null)
        setActionMessage(null)

        const trimmedName = name.trim()

        if (!trimmedName) {
            setActionError('Введите название плейлиста')
            return
        }

        setIsSaving(true)

        try {
            const updated = await updatePlaylist(
                id,
                {
                    name: trimmedName,
                    is_public: isPublic,
                },
                accessToken,
            )

            setPlaylist(updated)
            setName(updated.name)
            setIsPublic(updated.is_public)
            setActionMessage('Изменения сохранены')
        } catch (error) {
            setActionError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось сохранить изменения',
            )
        } finally {
            setIsSaving(false)
        }
    }

    async function handleDelete() {
        if (!accessToken || !isOwner || isBusy) return

        if (!window.confirm('Вы действительно хотите удалить плейлист?')) {
            return
        }

        setActionError(null)
        setActionMessage(null)
        setIsDeleting(true)

        try {
            await deletePlaylist(id, accessToken)

            if (isMounted.current) {
                navigate('/playlists', { replace: true })
            }
        } catch (error) {
            setActionError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось удалить плейлист',
            )
        } finally {
            setIsDeleting(false)
        }
    }

    async function refreshPlaylistTracks() {
        try {
            const [updatedPlaylist, updatedTracks] = await Promise.all([
                getPlaylistById(id, accessToken),
                loadPlaylistTracks(id, accessToken),
            ])

            setPlaylist(updatedPlaylist)
            setTracks(updatedTracks)
        } catch {
            setError(
                'Не удалось обновить данные плейлиста. Повторите загрузку',
            )
        }
    }

    async function handleAddTrack(trackId: string) {
        if (!accessToken || !isOwner || isBusy) return

        setTrackError(null)
        setTrackMessage(null)

        if (tracks.some(({ track }) => track.id === trackId)) {
            setTrackError('Трек уже есть в плейлисте')
            return
        }

        setIsTrackAction(true)

        try {
            await addTrackToPlaylist(
                id,
                { track_id: trackId },
                accessToken,
            )

            setTrackMessage('Трек добавлен в плейлист')
            await refreshPlaylistTracks()
        } catch (error) {
            setTrackError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось добавить трек в плейлист'
            )
        } finally {
            setIsTrackAction(false)
        }
    }

    async function handleRemoveTrack(trackId: string) {
        if (!accessToken || !isOwner || isBusy) return

        if (!window.confirm('Удалить трек из плейлиста?')) {
            return
        }

        setTrackError(null)
        setTrackMessage(null)
        setIsTrackAction(true)

        try {
            await removeTrackFromPlaylist(
                id,
                trackId,
                accessToken,
            )

            setSelectedTrackId((current) =>
                current === trackId ? null : current
            )

            setTrackMessage('Трек удален из плейлиста')
            await refreshPlaylistTracks()
        } catch (error) {
            setTrackError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось удалить трек из плейлиста'
            )
        } finally {
            setIsTrackAction(false)
        }
    }

    async function handleMoveTrack(
        trackId: string,
        direction: -1 | 1,
    ) {
        if (!accessToken || !isOwner || isBusy) return

        const trackIds = tracks.map(({ track }) => track.id)
        const currentIndex = trackIds.indexOf(trackId)
        const nextIndex = currentIndex + direction

        if (
            currentIndex === -1 ||
            nextIndex < 0 ||
            nextIndex >= trackIds.length
        ) {
            return
        }

        const [movedTrackId] = trackIds.splice(currentIndex, 1)
        trackIds.splice(nextIndex, 0, movedTrackId)

        setTrackError(null)
        setTrackMessage(null)
        setIsTrackAction(true)

        try {
            await updatePlaylistTrackOrder(
                id,
                { track_ids: trackIds },
                accessToken,
            )

            setTrackMessage('Порядок треков сохранен')
            await refreshPlaylistTracks()
        } catch (error) {
            setTrackError(
                error instanceof ApiClientError
                    ? error.message
                    : 'Не удалось изменить порядок треков',
            )
        } finally {
            setIsTrackAction(false)
        }
    }

    return (
        <section className="track-detail playlist-detail">
            {accessToken ? (
                <Link to="/playlists">Мои плейлисты</Link>
            ) : (
                <Link to="/">Вернуться к каталогу</Link>
            )}

            {isLoading && <p>Загрузка плейлиста...</p>}

            {error && (
                <div>
                    <p className="catalog-error" role="alert">
                        {error}
                    </p>

                    <button type="button" onClick={reloadPlaylist}>
                        Повторить
                    </button>
                </div>
            )}

            {!isLoading && !error && playlist && (
                <>
                    <h2>{playlist.name}</h2>

                    <p>
                        {playlist.is_public ? 'Публичный' : 'Приватный'}
                        {isOwner && ' · Ваш плейлист'}
                    </p>

                    <p>Треков: {playlist.track_count}</p>

                    {isOwner && (
                        <form
                            className="playlist-create-form"
                            onSubmit={handleUpdate}
                        >
                            <h3>Настройки плейлиста</h3>

                            <label>
                                Название
                                <input
                                    type="text"
                                    value={name}
                                    onChange={(event) => setName(event.target.value)}
                                    disabled={isBusy}
                                    required
                                />
                            </label>

                            <label>
                                Видимость
                                <select
                                    value={isPublic ? 'public' : 'private'}
                                    onChange={(event) =>
                                        setIsPublic(event.target.value === 'public')
                                    }
                                    disabled={isBusy}
                                >
                                    <option value="private">Приватный</option>
                                    <option value="public">Публичный</option>
                                </select>
                            </label>

                            <button
                                type="submit"
                                disabled={isBusy}
                            >
                                {isSaving ? 'Сохранение...' : 'Сохранить изменения'}
                            </button>

                            <button
                                type="button"
                                className="playlist-delete-button"
                                disabled={isBusy}
                                onClick={() => void handleDelete()}
                            >
                                {isDeleting ? 'Удаление...' : 'Удалить плейлист'}
                            </button>

                            {actionMessage && (
                                <p role="status">{actionMessage}</p>
                            )}

                            {actionError && (
                                <p className="catalog-error" role="alert">
                                    {actionError}
                                </p>
                            )}
                        </form>
                    )}

                    {isOwner && (
                        <PlaylistTrackPicker
                            existingTrackIds={tracks.map(({ track }) => track.id)}
                            disabled={isBusy}
                            onAdd={(trackId) => void handleAddTrack(trackId)}
                        />
                    )}

                    {trackMessage && (
                        <p role="status">{trackMessage}</p>
                    )}

                    {trackError && (
                        <p className="catalog-error" role="alert">
                            {trackError}
                        </p>
                    )}

                    <h3>Список Треков</h3>

                    {!accessToken && (
                        <p>
                            Для воспроизведения музыки необходимо{' '}
                            <Link to="/login">войти в аккаунт</Link>
                        </p>
                    )}

                    {accessToken && selectedTrack && (
                        <div className="playlist-player">
                            <h3>Сейчас выбрано</h3>
                            <p>
                                {selectedTrack.artist} - {selectedTrack.title}
                            </p>

                            <AudioPlayer
                                key={selectedTrack.id}
                                track={selectedTrack}
                                onSessionExpired={onSessionExpired}
                                autoPlay
                            />
                        </div>
                    )}

                    {tracks.length === 0 && (
                        <p>В плейлисте пока нет треков</p>
                    )}

                    <div className="playlist-tracks">
                        {tracks.map(({ position, track }, index) => (
                            <article
                                className="track-card playlist-track-item"
                                key={track.id}
                            >
                                <div className="playlist-track-info">
                                    <h3>
                                        {position + 1}. {track.title}
                                    </h3>

                                    <p>{track.artist}</p>
                                    <p>Жанр: {track.genre}</p>

                                    {accessToken && (
                                        <button
                                            type="button"
                                            disabled={
                                                !track.audio_url ||
                                                selectedTrackId === track.id
                                            }
                                            onClick={() => setSelectedTrackId(track.id)}
                                        >
                                            {selectedTrackId === track.id
                                                ? 'Трек выбран'
                                                : 'Воспроизвести'}
                                        </button>
                                    )}
                                </div>

                                {isOwner && (
                                    <div className="playlist-track-actions">
                                        <button
                                            type="button"
                                            disabled={isBusy || index === 0}
                                            onClick={() =>
                                                void handleMoveTrack(track.id, -1)
                                            }
                                        >
                                            ↑ Вверх
                                        </button>

                                        <button
                                            type="button"
                                            disabled={
                                                isBusy || index === tracks.length - 1
                                            }
                                            onClick={() =>
                                                void handleMoveTrack(track.id, 1)
                                            }
                                        >
                                            ↓ Вниз
                                        </button>

                                        <button
                                            type="button"
                                            className="playlist-delete-button"
                                            disabled={isBusy}
                                            onClick={() =>
                                                void handleRemoveTrack(track.id)
                                            }
                                        >
                                            Удалить
                                        </button>
                                    </div>
                                )}
                            </article>
                        ))}
                    </div>
                </>
            )}
        </section>
    )
}

export default PlaylistDetail
