import type {TokenResponse, UserResponse} from '../types/Auth'

import { apiRequest } from './client'


let refreshInFlight: Promise<TokenResponse> | null = null


export function refreshSession(): Promise<TokenResponse> {
    if (refreshInFlight) {return refreshInFlight}

    refreshInFlight = apiRequest<TokenResponse>(
        '/auth/refresh',
        {
            method: 'POST',
            notifyUnauthorized: false
        }
    ).finally(() => {refreshInFlight = null})

    return refreshInFlight
}


export function getSessionUser(
    token: string
): Promise<UserResponse> {
    return apiRequest<UserResponse>('/users/me', {
        token,
        notifyUnauthorized: false,
    })
}


export async function logout(): Promise<void> {
    if (refreshInFlight) {
        try {
            await refreshInFlight
        } catch {
            // Продолжаем выход, даже если refresh завершился ошибкой.
        }
    }

    await apiRequest<void>('/auth/logout', {
        method: 'POST',
        notifyUnauthorized: false
    })
}