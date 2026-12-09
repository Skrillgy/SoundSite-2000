import type { Track } from '../types/Track'
import { mockTracks } from '../data/mockTracks'
import type { PaginationRequest } from '../types/Api'
import { apiRequest, ApiClientError } from './client'
import { isMockMode } from './config'

export async function getTrackPage(
    limit = 20,
    offset = 0,
    q = '',
    genre = ''
): Promise<PaginationRequest<Track>> {
    const search = q.trim()

    if (isMockMode) {
        const filteredTracks = mockTracks.filter((track) => {
            const matchesSearch =
            !search ||
            track.title.toLowerCase().includes(search.toLowerCase()) ||
            track.artist.toLowerCase().includes(search.toLowerCase())

            const matchesGenre =
            !genre || track.genre === genre

            return matchesSearch && matchesGenre
        })

        return {
            items: filteredTracks.slice(offset, offset + limit),
            total: filteredTracks.length,
            limit,
            offset,
        }
    }

    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    if (search) {
        params.set('q', search)
    }

    if (genre) {
        params.set('genre', genre)
    }

    return apiRequest<PaginationRequest<Track>>(
        `/tracks?${params.toString()}`
    )
}

export async function getAllTracks(
    q = '',
    genre = '',
): Promise<Track[]> {
    const pageSize = 100
    const allTracks: Track[] = []
    let offset = 0

    while (true) {
        const page = await getTrackPage(
            pageSize,
            offset,
            q,
            genre,
        )

        allTracks.push(...page.items)
        offset += page.items.length

        if (
            page.items.length === 0 ||
            offset >= page.total
        ) {
            break
        }
    }

    return allTracks
}

export async function getTrackById(trackId: string): Promise<Track> {
    if (isMockMode) {
        const track = mockTracks.find((item) => item.id === trackId)

        if (!track) {
            throw new ApiClientError(
                404,
                'TRACK_NOT_FOUND',
                'Трек не найден'
            )
        }

        return track
    }

    return apiRequest<Track>(
        `/tracks/${encodeURIComponent(trackId)}`
    )
}