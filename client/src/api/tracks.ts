import type { Track } from '../types/Track'
import { mockTracks } from '../data/mockTracks'
import type { PaginationRequest } from '../types/Api'
import { apiRequest } from './client'
import { isMockMode } from './config'

export async function getTrackPage(
    limit = 20,
    offset = 0
): Promise<PaginationRequest<Track>> {
    if (isMockMode) {
        return {
            items: mockTracks.slice(offset, offset + limit),
            total: mockTracks.length,
            limit,
            offset,
        }
    }

    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    return apiRequest<PaginationRequest<Track>>(
        `/tracks?${params.toString()}`
    )
}