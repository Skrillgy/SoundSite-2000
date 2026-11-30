
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
    addTrackToPlaylist,
    createPlaylist,
    deletePlaylist,
    getMyPlaylists,
    getPlaylistById,
    getPlaylistTracks,
    removeTrackFromPlaylist,
    updatePlaylist,
    updatePlaylistTrackOrder,
} from './playlists'

afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
})

describe('Playlist API', () => {
    it('передаёт Bearer-токен при создании плейлиста', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(
                JSON.stringify({ id: 'playlist-1', name: 'Избранное' }),
                { status: 201 },
            ),
        )
        vi.stubGlobal('fetch', fetchMock)

        await createPlaylist(
            { name: 'Избранное', is_public: true },
            'test-token',
        )

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('не передаёт токен при гостевом чтении публичного плейлиста', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify({ id: 'playlist-1' }), {
                status: 200,
            }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await getPlaylistById('playlist-1')

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.has('Authorization')).toBe(false)
    })

    it('не передаёт токен при гостевом чтении треков плейлиста', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(
                JSON.stringify({
                    items: [],
                    total: 0,
                    limit: 20,
                    offset: 0,
                }),
                { status: 200 },
            ),
        )
        vi.stubGlobal('fetch', fetchMock)

        await getPlaylistTracks('playlist-1')

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.has('Authorization')).toBe(false)
    })

    it('передаёт limit и offset при запросе списка плейлистов', async () => {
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

        await getMyPlaylists(10, 20, 'test-token')

        const [url] = fetchMock.mock.calls[0] as [string, RequestInit]

        expect(url).toContain('limit=10')
        expect(url).toContain('offset=20')
    })

    it('передаёт токен при добавлении трека в плейлист', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await addTrackToPlaylist(
            'playlist-1',
            { track_id: 'track-1' },
            'test-token',
        )

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('корректно обрабатывает ответ 204 с пустым телом', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await expect(
            deletePlaylist('playlist-1', 'test-token'),
        ).resolves.toBeUndefined()
    })


    it('передаёт токен при обновлении плейлиста', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify({ id: 'playlist-1' }), {
                status: 200,
            }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await updatePlaylist(
            'playlist-1',
            { name: 'Новое название' },
            'test-token',
        )

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('передаёт токен при удалении трека', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await removeTrackFromPlaylist(
            'playlist-1',
            'track-1',
            'test-token',
        )

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })

    it('передаёт токен при изменении порядка треков', async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, { status: 204 }),
        )
        vi.stubGlobal('fetch', fetchMock)

        await updatePlaylistTrackOrder(
            'playlist-1',
            { track_ids: ['track-2', 'track-1'] },
            'test-token',
        )

        const request = fetchMock.mock.calls[0][1] as RequestInit
        const headers = new Headers(request.headers)

        expect(headers.get('Authorization')).toBe('Bearer test-token')
    })


    it.each([401, 403, 404, 409])(
        'преобразует HTTP-ошибку %i в ApiClientError',
        async (status) => {
            vi.stubGlobal('window', {
                dispatchEvent: vi.fn(),
            })

            const fetchMock = vi.fn().mockResolvedValue(
                new Response(
                    JSON.stringify({
                        error: {
                            code: 'TEST_ERROR',
                            message: 'Ошибка тестирования',
                            details: {},
                        },
                    }),
                    {
                        status,
                        headers: { 'Content-Type': 'application/json' },
                    },
                ),
            )
            vi.stubGlobal('fetch', fetchMock)

            await expect(
                getPlaylistById('playlist-1'),
            ).rejects.toMatchObject({
                name: 'ApiClientError',
                status,
                code: 'TEST_ERROR',
            })
        },
    )
})
