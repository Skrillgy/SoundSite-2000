import { apiRequest } from './client'

export type SoundBlindTrack = {
    track_id: string
    audio_url: string
    duration_ms: number
}

export async function getNextSoundBlindTrack(
    token: string,
    excludeTrackId?: string,
): Promise<SoundBlindTrack> {
    const params = new URLSearchParams()

    if (excludeTrackId) {
        params.set('exclude_track_id', excludeTrackId)
    }

    const query = params.toString()
    const path = `/sound-blind/next${query ? `?${query}` : ''}`

    return apiRequest<SoundBlindTrack>(path, { token })
}