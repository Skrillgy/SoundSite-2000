import type { TokenResponse } from '../types/Auth'
import { apiRequest } from './client'

export function refreshSession(token: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>('/auth/refresh', {
        method: 'POST',
        token,
    })
}

export async function logout(): Promise<void> {
    await apiRequest<void>('/auth/logout', {
        method: 'POST',
    })
}