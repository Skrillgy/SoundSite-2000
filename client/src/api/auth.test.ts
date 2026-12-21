import { afterEach, describe, expect, it, vi } from 'vitest'

import { refreshSession, logout } from './auth'


const tokenResponse = {
    access_token: 'new-access-token',
    token_type: 'Bearer',
    expires_in: 3600
}


function tokenResponseMock() {
    return new Response(JSON.stringify(tokenResponse), {
        status: 200,
        headers: {
            'Content-Type': 'application/json'
        }
    })
}


afterEach(() => {
    vi.unstubAllGlobals()
})


describe('Refresh API', () => {
    it('использует один запрос для одновременного refresh', async () => {
        const fetchMock = vi.fn()
            .mockImplementation(async () => tokenResponseMock())

        vi.stubGlobal('fetch', fetchMock)

        const first = refreshSession()
        const second = refreshSession()

        expect(first).toBe(second)
        expect(fetchMock).toHaveBeenCalledTimes(1)

        const result = await first

        expect(result).toEqual(tokenResponse)
        expect(await second).toEqual(tokenResponse)

        const options = fetchMock.mock.calls[0][1]

        expect(options.method).toBe('POST')
        expect(options.credentials).toBe('include')

        expect(
            new Headers(options.headers).has('Authorization'),
        ).toBe(false)

        await refreshSession()

        expect(fetchMock).toHaveBeenCalledTimes(2)
    })

    it('разрешает повторный refresh после сетевой ошибки', async () => {
        const fetchMock = vi.fn()
            .mockRejectedValueOnce(new Error('Network error'))
            .mockResolvedValueOnce(tokenResponseMock())

        vi.stubGlobal('fetch', fetchMock)

        await expect(refreshSession()).rejects.toThrow(
            'Network error'
        )

        await expect(refreshSession()).resolves.toEqual(
            tokenResponse
        )

        expect(fetchMock).toHaveBeenCalledTimes(2)
    })

    it('выполняет logout после завершения активного refresh', async () => {
        const fetchMock = vi.fn()
            .mockResolvedValueOnce(tokenResponseMock())
            .mockResolvedValueOnce(
                new Response(null, { status: 204 })
            )

        vi.stubGlobal('fetch', fetchMock)

        const refreshing = refreshSession()
        const loggingOut = logout()

        expect(fetchMock).toHaveBeenCalledTimes(1)

        await Promise.all([refreshing, loggingOut])

        expect(fetchMock).toHaveBeenCalledTimes(2)

        expect(fetchMock.mock.calls[0][0]).toContain(
            '/auth/refresh'
        )

        expect(fetchMock.mock.calls[1][0]).toContain(
            '/auth/logout'
        )
    })
})