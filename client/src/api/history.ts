import { apiRequest } from './client'
import type { Track } from '../types/Track'

export type HistoryItem = {
    playback_id: string
    track: Track
    started_at: string
    last_event_at: string
    position_ms: number
    listened_ms: number
    is_completed: boolean
    completed_at: string | null
    is_closed: boolean
    last_event_type: 'start' | 'progress' | 'completed' | 'stop'
}

export type HistoryResponse = {
    items: HistoryItem[]
    total: number
    limit: number
    offset: number
}

export function getListeningHistory(
    token: string,
    limit = 20,
    offset = 0,
): Promise<HistoryResponse> {
    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    return apiRequest<HistoryResponse>(
        `/users/me/history?${params.toString()}`,
        { token },
    )
}