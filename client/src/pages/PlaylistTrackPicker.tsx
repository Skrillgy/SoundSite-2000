import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { getTrackPage } from '../api/tracks'
import type { Track } from '../types/Track'

const PAGE_SIZE = 20

type PlaylistTrackPickerProps = {
    existingTrackIds: string[]
    disabled: boolean
    onAdd: (trackId: string) => void
}

function PlaylistTrackPicker({
    existingTrackIds,
    disabled,
    onAdd,
}: PlaylistTrackPickerProps) {
    const [tracks, setTracks] = useState<Track[]>([])
    const [searchInput, setSearchInput] = useState('')
    const [searchQuery, setSearchQuery] = useState('')

    const [page, setPage] = useState(0)
    const [total, setTotal] = useState(0)
    const [reloadKey, setReloadKey] = useState(0)

    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState<string | null>(null)

    useEffect(() => {
        let cancelled = false

        getTrackPage(PAGE_SIZE, page * PAGE_SIZE, searchQuery)
            .then((result) => {
                if (!cancelled) {
                    setTracks(result.items)
                    setTotal(result.total)
                }
            })
            .catch(() => {
                if (!cancelled) {
                    setError('Не удалось загрузить каталог треков')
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
    }, [page, searchQuery, reloadKey])

    function reloadTracks() {
        setIsLoading(true)
        setError(null)
        setTracks([])
        setReloadKey((value) => value + 1)
    }

    function handleSearch(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()

        setSearchQuery(searchInput.trim())
        setPage(0)
        reloadTracks()
    }

    function changePage(nextPage: number) {
        setIsLoading(true)
        setError(null)
        setTracks([])
        setPage(nextPage)
    }

    return (
        <section className="playlist-track-picker">
            <h3>Добавление треков</h3>

            <form
                className="catalog-search"
                onSubmit={handleSearch}
            >
                <input
                    type="search"
                    placeholder="Название или исполнитель"
                    aria-label="Поиск треков для плейлиста"
                    value={searchInput}
                    onChange={(event) =>
                        setSearchInput(event.target.value)
                    }
                    disabled={disabled}
                />

                <button type="submit" disabled={disabled}>
                    Найти
                </button>
            </form>

            {isLoading && <p>Загрузка каталога...</p>}

            {error && (
                <div>
                    <p className="catalog-error" role="alert">
                        {error}
                    </p>

                    <button
                        type="button"
                        onClick={reloadTracks}
                        disabled={disabled}
                    >
                        Повторить
                    </button>
                </div>
            )}

            {!isLoading && !error && tracks.length === 0 && (
                <p>Треки не найдены</p>
            )}

            <div className="playlist-picker-list">
                {tracks.map((track) => {
                    const alreadyAdded =
                        existingTrackIds.includes(track.id)

                    return (
                        <article
                            className="track-card playlist-picker-item"
                            key={track.id}
                        >
                            <div>
                                <h3>{track.title}</h3>
                                <p>{track.artist}</p>
                            </div>

                            <button
                                type="button"
                                disabled={disabled || alreadyAdded}
                                onClick={() => onAdd(track.id)}
                            >
                                {alreadyAdded
                                    ? 'Добавлен'
                                    : 'Добавить'}
                            </button>
                        </article>
                    )
                })}
            </div>

            {!isLoading && !error && total > PAGE_SIZE && (
                <div className="catalog-pagination">
                    <button
                        type="button"
                        disabled={disabled || page === 0}
                        onClick={() => changePage(page - 1)}
                    >
                        Назад
                    </button>

                    <span>
                        Страница {page + 1} из{' '}
                        {Math.ceil(total / PAGE_SIZE)}
                    </span>

                    <button
                        type="button"
                        disabled={
                            disabled ||
                            (page + 1) * PAGE_SIZE >= total
                        }
                        onClick={() => changePage(page + 1)}
                    >
                        Вперед
                    </button>
                </div>
            )}
        </section>
    )
}

export default PlaylistTrackPicker
