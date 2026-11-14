import type { Track } from './Track'

export type ListeningHistoryItem = {
    playback_id: string
    track: Track
    started_at: string
    last_event_at: string
    position_ms: number
    listened_ms: number
    is_completed: boolean
    completed_at: string | null
    is_closed: boolean
    last_event_type: string
}