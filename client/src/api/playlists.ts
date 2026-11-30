
import type { PaginationRequest } from '../types/Api'
import type {
    AddTrackToPlaylistRequest,
    CreatePlaylistRequest,
    Playlist,
    PlaylistTrack,
    UpdatePlaylistRequest,
    UpdatePlaylistTrackOrderRequest,
} from '../types/Playlist'
import { apiRequest } from './client'

// Создание плейлиста (POST /playlists)
export async function createPlaylist(
    payload: CreatePlaylistRequest,
    token: string,
): Promise<Playlist> {
    return apiRequest<Playlist>('/playlists', {
        method: 'POST',
        body: payload,
        token,
    })
}

// Получение списка своих плейлистов (GET /playlists)
export async function getMyPlaylists(
    limit = 20,
    offset = 0,
    token: string,
): Promise<PaginationRequest<Playlist>> {
    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    return apiRequest<PaginationRequest<Playlist>>(
        `/playlists?${params.toString()}`,
        { token },
    )
}

// Получение плейлиста по ID (GET /playlists/{playlist_id})
// Токен необязателен: публичный плейлист доступен гостю.
export async function getPlaylistById(
    playlistId: string,
    token?: string,
): Promise<Playlist> {
    return apiRequest<Playlist>(
        `/playlists/${encodeURIComponent(playlistId)}`,
        token ? { token } : {},
    )
}

// Обновление плейлиста (PATCH /playlists/{playlist_id})
export async function updatePlaylist(
    playlistId: string,
    payload: UpdatePlaylistRequest,
    token: string,
): Promise<Playlist> {
    return apiRequest<Playlist>(
        `/playlists/${encodeURIComponent(playlistId)}`,
        {
            method: 'PATCH',
            body: payload,
            token,
        },
    )
}

// Удаление плейлиста (DELETE /playlists/{playlist_id})
export async function deletePlaylist(
    playlistId: string,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/playlists/${encodeURIComponent(playlistId)}`,
        {
            method: 'DELETE',
            token,
        },
    )
}

// Получение треков плейлиста (GET /playlists/{playlist_id}/tracks)
// Токен необязателен: публичный плейлист доступен гостю.
export async function getPlaylistTracks(
    playlistId: string,
    limit = 20,
    offset = 0,
    token?: string,
): Promise<PaginationRequest<PlaylistTrack>> {
    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    return apiRequest<PaginationRequest<PlaylistTrack>>(
        `/playlists/${encodeURIComponent(playlistId)}/tracks?${params.toString()}`,
        token ? { token } : {},
    )
}

// Добавление трека в плейлист (POST /playlists/{playlist_id}/tracks)
export async function addTrackToPlaylist(
    playlistId: string,
    payload: AddTrackToPlaylistRequest,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/playlists/${encodeURIComponent(playlistId)}/tracks`,
        {
            method: 'POST',
            body: payload,
            token,
        },
    )
}

// Удаление трека из плейлиста (DELETE /playlists/{playlist_id}/tracks/{track_id})
export async function removeTrackFromPlaylist(
    playlistId: string,
    trackId: string,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/playlists/${encodeURIComponent(playlistId)}/tracks/${encodeURIComponent(trackId)}`,
        {
            method: 'DELETE',
            token,
        },
    )
}

// Изменение порядка треков (PUT /playlists/{playlist_id}/tracks/order)
export async function updatePlaylistTrackOrder(
    playlistId: string,
    payload: UpdatePlaylistTrackOrderRequest,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/playlists/${encodeURIComponent(playlistId)}/tracks/order`,
        {
            method: 'PUT',
            body: payload,
            token,
        },
    )
}
