import { apiRequest } from './client'

export type ListeningEventType =
    | 'start'
    | 'progress'
    | 'completed'
    | 'stop'

export type ListeningEventRequest = {
    event_id: string
    playback_id: string
    track_id: string
    type: ListeningEventType
    sequence: number
    position_ms: number
    listened_ms: number
}

export type ListeningEventResponse = {
    event_id: string
    playback_id: string
    accepted: boolean
}

export function sendListeningEvent(
    data: ListeningEventRequest,
    token: string,
): Promise<ListeningEventResponse> {
    return apiRequest<ListeningEventResponse>('/listening-events', {
        method: 'POST',
        body: data,
        token,
    })
}