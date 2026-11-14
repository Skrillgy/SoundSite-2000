import { apiRequest } from './client'

export type ApiHealth = {
    status: string
    database: string
}

export function getApiHealth(): Promise<ApiHealth> {
    return apiRequest<ApiHealth>('/health')
}
