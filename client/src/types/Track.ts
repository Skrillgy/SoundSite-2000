export type Track = {
    id: string
    title: string
    artist: string
    album: string | null
    genre: string
    duration_ms: number
    cover_url: string | null
    audio_url: string
    license: string
    license_url: string
    source_url: string
}