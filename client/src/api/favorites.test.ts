import { afterEach, describe, expect, it, vi } from 'vitest'
import {
    getFavorites,
    addFavorite,
    removeFavorite,
} from './favorites'

afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
})

describe('Favorites API', () => {
    it('передаёт Bearer-токен и параметры пагинации при получении избранного', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(
                JSON.stringify({
                    items: [],
                    total: 0,
                    limit: 10,
                    offset: 20,
                }),
                { status: 200 },
            ),
        )
        vi.stubGlobal('fetch', fetchMock)

        await getFavorites(10, 20, 'test-token')

        const [url, request] = fetchMock.mock.calls[0] as [string, RequestInit]
        const headers = new Headers(request.headers)

        expect(url).toContain('limit=10')
        expect(url).toContain('offset=20')
        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('отправляет PUT-запрос при добавлении трека в избранное', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await addFavorite('track-1', 'test-token')

        const [url, request] = fetchMock.mock.calls[0] as [string, RequestInit]
        const headers = new Headers(request.headers)

        expect(url).toContain('/users/me/favorites/track-1')
        expect(request.method).toBe('PUT')
        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('отправляет DELETE-запрос при удалении трека из избранного', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await removeFavorite('track-1', 'test-token')

        const [url, request] = fetchMock.mock.calls[0] as [string, RequestInit]
        const headers = new Headers(request.headers)

        expect(url).toContain('/users/me/favorites/track-1')
        expect(request.method).toBe('DELETE')
        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('корректно обрабатывает ответ 204 с пустым телом', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await expect(
            addFavorite('track-1', 'test-token'),
        ).resolves.toBeUndefined()
    })
})