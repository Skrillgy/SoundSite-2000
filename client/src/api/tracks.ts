import type { Track } from '../types/Track'
import type { PaginatedResponse } from '../types/Api'
import { apiRequest } from './client'

export async function getTracks(): Promise<Track[]> {
    const response = await apiRequest<PaginatedResponse<Track>>(
        '/api/v1/tracks',
    )

    return response.items
}