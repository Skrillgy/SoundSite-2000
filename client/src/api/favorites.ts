
import type { PaginationRequest } from '../types/Api'
import type { Track } from '../types/Track'
import { apiRequest } from './client'

// Получение списка избранных треков (GET /users/me/favorites)
export async function getFavorites(
    limit = 20,
    offset = 0,
    token: string,
): Promise<PaginationRequest<Track>> {
    const params = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })

    return apiRequest<PaginationRequest<Track>>(
        `/users/me/favorites?${params.toString()}`,
        { token },
    )
}

// Добавление трека в избранное (PUT /users/me/favorites/{track_id})
export async function addFavorite(
    trackId: string,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/users/me/favorites/${encodeURIComponent(trackId)}`,
        {
            method: 'PUT',
            token,
        },
    )
}

// Удаление трека из избранного (DELETE /users/me/favorites/{track_id})
export async function removeFavorite(
    trackId: string,
    token: string,
): Promise<void> {
    return apiRequest<void>(
        `/users/me/favorites/${encodeURIComponent(trackId)}`,
        {
            method: 'DELETE',
            token,
        },
    )
}
