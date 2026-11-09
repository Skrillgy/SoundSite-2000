import { useEffect, useState } from 'react'
import type { Track } from '../types/Track'
import { getTracks } from '../api/tracks'

function formatDuration(durationMs: number): string {
    const totalSeconds = Math.floor(durationMs / 1000)
    const minutes = Math.floor(totalSeconds / 60)
    const seconds = totalSeconds % 60

    return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

function Catalog() {

    const [tracks, setTracks] = useState<Track[]>([])
    const [isLoading, setIsLoading] = useState(true)
		const [error, setError] = useState<string | null>(null)

    useEffect(() => {
        getTracks()
          .then(setTracks)
          .catch((error) => {
						console.error('Ошибка загрузки треков:', error)
						setError('Не удалось загрузить каталог. Попробуйте позже')
					})
					.finally(() => {
						setIsLoading(false)
					})
    }, [])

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
                <article className="track-card" key={track.id}>
                    <div className="track-cover">
											{track.cover_url ? (
												<img
													src={track.cover_url}
													alt={`Обложка: ${track.title}`}
													loading="lazy"
												/>
											) : (
												'♪'
											)}
                    </div>

                    <h3>{track.title}</h3>
                    <p>{track.artist}</p>
                    <p>Альбом: {track.album}</p>
                    <p>Жанр: {track.genre}</p>
                    <p>Длительность: {formatDuration(track.duration_ms)}</p>
                </article>
                ))}
            </div>
        </section>
    )
}

export default Catalog