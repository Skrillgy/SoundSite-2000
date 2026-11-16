import { useEffect, useState } from 'react'
import type { Track } from '../types/Track'
import { getTrackPage } from '../api/tracks'
import { Link } from 'react-router'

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

function Catalog() {

  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [tracks, setTracks] = useState<Track[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  function changePage(nextPage: number) {
    setIsLoading(true)
    setError(null)
    setTracks([])
    setPage(nextPage)
  }

  useEffect(() => {
    let cancelled = false

    getTrackPage(PAGE_SIZE, page * PAGE_SIZE)
      .then((result) => {
        if (!cancelled) {
          setTracks(result.items)
          setTotal(result.total)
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
  }, [page])

  return (
    <section>
      <h2>Каталог музыкальных треков</h2>

      {isLoading && <p>Загрузка треков...</p>}

      {error && <p className="catalog-error">{error}</p>}

      {!isLoading && !error && tracks.length === 0 && (
        <p>В каталоге пока нет музыкальных композиций</p>
      )}

      <div className="track-grid">
        {tracks.map((track) => (
          <Link
            className="track-card-link"
            key={track.id}
            to={`/tracks/${encodeURIComponent(track.id)}`}
          >
            <article className="track-card">
              <TrackCover track={track} />

              <h3>{track.title}</h3>
              <p>{track.artist}</p>
              <p>Альбом: {track.album ?? 'Не указан'}</p>
              <p>Жанр: {track.genre}</p>
              <p>Длительность: {formatDuration(track.duration_ms)}</p>
            </article>
          </Link>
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
    </section>
  )
}

export default Catalog