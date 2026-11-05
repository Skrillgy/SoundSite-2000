export type ListeningEvent = string

export type ListeningEventRequest = {
    event_id: string
    playback_id: string
    track_id: string
    sequence: number
    type: ListeningEvent
    position_ms: number
    listened_ms: number
 }

export type ListeningEventResponse = {
    event_id: string
    playback_id: string
    accepted: boolean
} 