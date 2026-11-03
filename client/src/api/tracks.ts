import type { Track } from '../types/Track'
import { mockTracks } from '../data/mockTracks'

export function getTracks(): Promise<Track[]> {
    return Promise.resolve(mockTracks)
}
