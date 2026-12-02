import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import type { Playlist } from '../types/Playlist'
import { createPlaylist, getMyPlaylists } from '../api/playlists'
import { ApiClientError } from '../api/client'
import { Link } from 'react-router'

const PAGE_SIZE = 20

type MyPlaylistsProps = {
    accessToken: string
}

function MyPlaylists({ accessToken }: MyPlaylistsProps) {
    const [playlists, setPlaylists] = useState<Playlist[]>([])
    const [page, setPage] = useState(0)
    const [total, setTotal] = useState(0)
    const [reloadKey, setReloadKey] = useState(0)

    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    const [name, setName] = useState('')
    const [isPublic, setIsPublic] = useState(false)
    const [isCreating, setIsCreating] = useState(false)
    const [createError, setCreateError] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

        getMyPlaylists(PAGE_SIZE, page * PAGE_SIZE, accessToken)
            .then((result) => {
                if (!cancelled) {
                    setPlaylists(result.items)
                    setTotal(result.total)
                }
            })
            .catch(() => {
                if (!cancelled) {
                    setError('Не удалось загрузить плейлисты')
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
        setPlaylists([])
        setPage(nextPage)
    }

    function reloadPlaylists() {
        setIsLoading(true)
        setError(null)
        setPlaylists([])
        setReloadKey((value) => value + 1)
    }

    async function handleCreate(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()

        if (isCreating) return

        const trimmedName = name.trim()

        setCreateError(null)

        if (!trimmedName) {
            setCreateError('Введите название плейлиста')
            return
        }

        setIsCreating(true)

        try {
            await createPlaylist(
                {
                    name: trimmedName,
                    is_public: isPublic,
                },
                accessToken,
            )

            setName('')
            setIsPublic(false)
            setPage(0)
            reloadPlaylists()
        } catch (error) {
            setCreateError(
                error instanceof ApiClientError
                ? error.message
                : 'Не удалось создать плейлист. Попробуйте снова',
            )
        } finally {
            setIsCreating(false)
        }
    }

    return (
        <section>
            <h2>Мои плейлисты</h2>

            <form className="playlist-create-form" onSubmit={handleCreate}>
                <h3>Создание плейлиста</h3>

                <label>
                    Название
                    <input
                        type="text"
                        value={name}
                        placeholder="Введите название плейлиста"
                        onChange={(event) => setName(event.target.value)}
                        disabled={isCreating}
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
                        disabled={isCreating}
                    >
                        <option value="private">Приватный</option>
                        <option value="public">Публичный</option>
                    </select>
                </label>

                <button type="submit" disabled={isCreating}>
                    {isCreating ? 'Создание...' : 'Создать плейлист'}
                </button>

                {createError && (
                    <p className="catalog-error" role="alert">
                        {createError}
                    </p>
                )}
            </form>

            {isLoading && <p>Загрузка плейлистов...</p>}

            {error && (
                <div>
                    <p className="catalog-error" role="alert">
                        {error}
                    </p>

                    <button type="button" onClick={reloadPlaylists}>
                        Повторить
                    </button>
                </div>
            )}

            {!isLoading && !error && playlists.length === 0 && (
                <p>У вас пока нет плейлистов</p>
            )}

            <div className="track-grid">
                {playlists.map((playlist) => (
                    <Link
                        className="track-card-link"
                        key={playlist.id}
                        to={`/playlists/${encodeURIComponent(playlist.id)}`}
                    >
                        <article className="track-card">
                            <div className="track-cover" aria-hidden="true">
                                ♪
                            </div>

                            <h3>{playlist.name}</h3>

                            <p>
                                {playlist.is_public ? 'Публичный' : 'Приватный'}
                            </p>

                            <p>Треков: {playlist.track_count}</p>
                        </article>
                    </Link>
                ))}
            </div>

            {!isLoading && !error && total > PAGE_SIZE && (
                <div className="catalog-pagination">
                    <button
                        type="button"
                        disabled={page === 0}
                        onClick={() => changePage(page - 1)}
                    >
                        Назад
                    </button>

                    <span>
                        Страница {page + 1} из {Math.ceil(total / PAGE_SIZE)}
                    </span>

                    <button
                        type="button"
                        disabled={(page + 1) * PAGE_SIZE >= total}
                        onClick={() => changePage(page + 1)}
                    >
                        Вперед
                    </button>
                </div>
            )}
        </section>
    )
}

export default MyPlaylists