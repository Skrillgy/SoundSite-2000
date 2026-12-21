import { getFavorites, addFavorite, removeFavorite } from '../api/favorites'
import { ApiClientError } from '../api/client'
import { useEffect, useState } from 'react'
import type { Track } from '../types/Track'
import { getAllTracks } from '../api/tracks'
import { Link } from 'react-router'
import RecommendationList from '../components/RecommendationList'

function formatDuration(durationMs: number): string {
  const totalSeconds = Math.floor(durationMs / 1000)
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60

  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

const PAGE_SIZE = 20

function TrackCover({ track }: { track: Track }) {
  const [imageFailed, setImageFailed] = useState(false)

  return (
    <div className="track-cover">
      {track.cover_url && !imageFailed ? (
        <img
          src={track.cover_url}
          alt={`Обложка: ${track.title}`}
          loading="lazy"
          onError={() => setImageFailed(true)}
        />
      ) : (
        '♪'
      )}
    </div>
  )
}

type CatalogProps = {
  accessToken?: string
  onPlayTrack?: (track: Track, queue: Track[]) => void
}

function Catalog({ accessToken, onPlayTrack }: CatalogProps) {

  const [searchInput, setSearchInput] = useState('')
  const [searchQuery, setSearchQuery] = useState('')

  const [genreInput, setGenreInput] = useState('')
  const [genreFilter, setGenreFilter] = useState('')

  const [reloadKey, setReloadKey] = useState(0)

  const [page, setPage] = useState(0)
  const [allTracks, setAllTracks] = useState<Track[]>([])

  const tracks = allTracks.slice(
    page * PAGE_SIZE,
    (page + 1) * PAGE_SIZE,
  )

  const total = allTracks.length

  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [favoriteIds, setFavoriteIds] = useState<Set<string>>(new Set())
const [favoritePending, setFavoritePending] = useState<Set<string>>(new Set())
const [favoriteError, setFavoriteError] = useState<string | null>(null)
const [favoritesReady, setFavoritesReady] = useState(false)

  function changePage(nextPage: number) {
    setPage(nextPage)
  }

  useEffect(() => {
    let cancelled = false

    getAllTracks(searchQuery, genreFilter)
      .then((result) => {
        if (!cancelled) {
          setAllTracks(result)
        }
      })
      .catch((error) => {
        if (!cancelled) {
          console.error('Ошибка загрузки треков:', error)
          setError('Не удалось загрузить каталог. Попробуйте позже')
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
  }, [searchQuery, genreFilter, reloadKey])

  useEffect(() => {
  let cancelled = false

  if (!accessToken) return

  async function loadFavorites() {
    try {
      const firstPage = await getFavorites(100, 0, accessToken!)
      const ids = new Set(firstPage.items.map((track) => track.id))

      for (let offset = 100; offset < firstPage.total; offset += 100) {
        const page = await getFavorites(100, offset, accessToken!)
        page.items.forEach((track) => ids.add(track.id))
      }

      if (!cancelled) {
        setFavoriteIds(ids)
        setFavoriteError(null)
        setFavoritesReady(true)
      }
    } catch {
      if (!cancelled) {
        setFavoriteError('Не удалось загрузить избранное')
      }
    }
  }

  loadFavorites()

  return () => {
    cancelled = true
  }
}, [accessToken])


  async function toggleFavorite(trackId: string) {
    if (!accessToken || !favoritesReady || favoritePending.has(trackId)) return

    const isFavorite = favoriteIds.has(trackId)

    setFavoritePending((current) => new Set<string>(current).add(trackId))
    setFavoriteError(null)

    try {
      if (isFavorite) {
        await removeFavorite(trackId, accessToken)

        setFavoriteIds((current) => {
          const next = new Set<string>(current)
          next.delete(trackId)
          return next
        })
      } else {
        await addFavorite(trackId, accessToken)

        setFavoriteIds((current) => new Set<string>(current).add(trackId))
      }
    } catch (error) {
      setFavoriteError(
        error instanceof ApiClientError
          ? error.message
          : 'Не удалось изменить избранное',
      )
    } finally {
      setFavoritePending((current) => {
        const next = new Set<string>(current)
        next.delete(trackId)
        return next
      })
    }
  }


  return (
    <section>
      <h2>Каталог музыкальных треков</h2>
      <form
        className="catalog-search"
        onSubmit={(event) => {
          event.preventDefault()

          const nextQuery = searchInput.trim()

          const nextGenre = genreInput.trim()

          setIsLoading(true)
          setError(null)
          setAllTracks([])
          setPage(0)
          setSearchQuery(nextQuery)
          setGenreFilter(nextGenre)
          setReloadKey((value) => value + 1)
        }}
      >
        <input
          type="search"
          placeholder="Поиск по названию или исполнителю"
          aria-label="Поиск треков"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
        />

        <input
          type="text"
          placeholder="Жанр (например, rock)"
          aria-label="Фильтр по жанру"
          value={genreInput}
          onChange={(event) => setGenreInput(event.target.value)}
        />

        <button type="submit">Найти</button>
      </form>

      {favoriteError && (
  <p className="catalog-error" role="alert">
    {favoriteError}
  </p>
)}

      {isLoading && <p>Загрузка треков...</p>}

      {error && <p className="catalog-error">{error}</p>}

      {!isLoading && !error && tracks.length === 0 && (
        <p>
          {searchQuery || genreFilter
          ? 'По вашему запросу ничего не найдено'
          : 'В каталоге пока нет музыкальных композиций'}
        </p>
      )}

<div className="track-grid">
  {tracks.map((track) => (
    <article className="track-card" key={track.id}>
      <Link
        className="track-card-link"
        to={`/tracks/${encodeURIComponent(track.id)}`}
        state={{
          queue: allTracks.filter((item) => Boolean(item.audio_url)),
        }}
      >
        <TrackCover track={track} />

        <h3>{track.title}</h3>
        <p>{track.artist}</p>
        <p>Альбом: {track.album ?? 'Не указан'}</p>
        <p>Жанр: {track.genre}</p>
        <p>Длительность: {formatDuration(track.duration_ms)}</p>
      </Link>

      {accessToken && (
        <button
          type="button"
          className="favorite-button"
          disabled={!favoritesReady || favoritePending.has(track.id)}
          onClick={() => toggleFavorite(track.id)}
          aria-pressed={favoriteIds.has(track.id)}
        >
          {favoritePending.has(track.id)
            ? 'Сохранение...'
            : favoriteIds.has(track.id)
              ? '♥ В избранном'
              : '♡ Нравится'}
        </button>
      )}
    </article>
  ))}
</div>


      {!isLoading && total > PAGE_SIZE && (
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

      <RecommendationList
        variant="popular"
        onPlayTrack={onPlayTrack}
      />
    </section>
  )
}

export default Catalog