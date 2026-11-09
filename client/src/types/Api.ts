export type PaginationRequest<T> = {
    items: T[]
    total: number
    limit: number
    offset: number
}

export type ApiError = {
    error: {
        code: string
        message: string
        details: Record<string, unknown>
    }
}