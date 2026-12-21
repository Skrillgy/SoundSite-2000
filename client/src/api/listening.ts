import { apiRequest, ApiClientError } from './client'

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

export async function sendListeningEvent(
    data: ListeningEventRequest,
    token: string,
): Promise<ListeningEventResponse> {
    const options = {
        method: 'POST' as const,
        body: data,
        token,
    }
    try {
        return await apiRequest<ListeningEventResponse>('/listening-events', options)
    } catch (error) {
        // The server may have accepted the event before the connection failed.
        // Retry with the identical payload so server-side idempotency applies.
        if (error instanceof ApiClientError && error.status < 500) throw error
        return apiRequest<ListeningEventResponse>('/listening-events', options)
    }
}
