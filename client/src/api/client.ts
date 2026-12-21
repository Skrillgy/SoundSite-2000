import type { ApiError } from '../types/Api'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

type ApiRequestOptions = {
    method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
    body?: unknown
    token?: string
    notifyUnauthorized?: boolean
}

export class ApiClientError extends Error {
    status: number
    code: string
    details: Record<string, unknown>

    constructor(
        status: number,
        code: string,
        message: string,
        details: Record<string, unknown> = {},
    ) {
        super(message)
        this.name = 'ApiClientError'
        this.status = status
        this.code = code
        this.details = details
    }
}

export async function apiRequest<T>(
    path: string,
    options: ApiRequestOptions = {},
): Promise<T> {
    const headers = new Headers()

    if (options.body !== undefined) {
        headers.set('Content-Type', 'application/json')
    }

    if (options.token) {
        headers.set('Authorization', `Bearer ${options.token}`)
    }

    const response = await fetch(`${API_BASE_URL}${path}`, {
        method: options.method ?? 'GET',
        headers,
        credentials: 'include',
        body:
            options.body !== undefined
                ? JSON.stringify(options.body)
                : undefined,
    })

    if (response.status === 204) {
        return undefined as T
    }

    if (!response.ok) {
    if (
        response.status === 401 &&
        path !== '/auth/login' &&
        options.notifyUnauthorized !== false
    ) {
         window.dispatchEvent(new Event('soundsite:unauthorized'))
    }

    let errorData: ApiError | undefined

        try {
            errorData = (await response.json()) as ApiError
        } catch {
            // Сервер вернул ответ без JSON.
        }

        throw new ApiClientError(
            response.status,
            errorData?.error?.code ?? 'INTERNAL_ERROR',
            errorData?.error?.message ?? 'Произошла ошибка при обращении к серверу',
            errorData?.error?.details ?? {},
        )
    }

    return (await response.json()) as T
}