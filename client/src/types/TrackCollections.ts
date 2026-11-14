import type { Track } from './Track'

export type PlaylistTrack = {
    position: number
    track: Track
}

export type Recommendation = {
    track: Track
    score: number
}