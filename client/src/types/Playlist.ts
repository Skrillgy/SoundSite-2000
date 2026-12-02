import type { Track } from './Track'
export type Playlist = {
    id: string
    owner_id: string
    name: string
    is_public: boolean
    created_at: string
    updated_at: string
    track_count: number
}

export type CreatePlaylistRequest = {
    name: string
    is_public: boolean
}

export type UpdatePlaylistRequest = {
    name?: string
    is_public?: boolean
}

export type PlaylistTrack = {
    position: number
    track: Track
}

export type AddTrackToPlaylistRequest = {
    track_id: string
}

export type UpdatePlaylistTrackOrderRequest = {
    track_ids: string[]
}