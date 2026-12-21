import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { StrictMode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { ListeningEventRequest } from './api/listening'
import type { Track } from './types/Track'

vi.mock('./api/config', () => ({ isMockMode: false }))

const first: Track = {
    id: 'track-1', title: 'Первый трек', artist: 'Первый артист',
    album: null, genre: 'rock', duration_ms: 20_000, cover_url: '/first.jpg',
    audio_url: '/api/v1/tracks/track-1/audio',
    license: 'CC BY', license_url: '', source_url: '',
}
const second: Track = {
    ...first, id: 'track-2', title: 'Второй трек',
    audio_url: '/api/v1/tracks/track-2/audio',
}

function jsonResponse(data: unknown, status = 200) {
    return new Response(JSON.stringify(data), { status })
}

function setupApi({ failFirstEvent = false, failCompleted = false } = {}) {
    const sent: ListeningEventRequest[] = []
    const accepted = new Map<string, ListeningEventRequest>()
    const fetched: string[] = []
    const fetchMock = vi.fn(async (input: string, init?: RequestInit) => {
        const url = new URL(input, 'http://localhost')
        fetched.push(url.pathname + url.search)
        if (url.pathname.endsWith('/health')) {
            return jsonResponse({ status: 'ok', database: 'ok' })
        }
        if (url.pathname.endsWith('/auth/login')) {
            return jsonResponse({ access_token: 'test-token', expires_in: 3600, token_type: 'bearer' })
        }
        if (url.pathname.endsWith('/auth/refresh')) {
            return jsonResponse({
                error: {
                    code: 'UNAUTHORIZED',
                    message: 'No active session',
                },
            }, 401)
        }

        if (url.pathname.endsWith('/users/me')) {
            return jsonResponse({
                id: '550e8400-e29b-41d4-a716-446655440000',
                email: 'user@example.com',
                created_at: '2026-12-21T00:00:00Z',
            })
        }
        if (url.pathname.endsWith('/recommendations/popular')) {
            return jsonResponse({
                items: [], total: 0, limit: 6, offset: 0,
            })
        }

        if (url.pathname.endsWith('/similar')) {
            return jsonResponse({
                items: [], total: 0, limit: 6, offset: 0,
            })
        }
        if (url.pathname.endsWith('/sound-blind/next')) {
            const track = url.searchParams.get('exclude_track_id') === first.id ? second : first
            return jsonResponse({
                track_id: track.id, audio_url: track.audio_url, duration_ms: track.duration_ms,
            })
        }
        if (url.pathname.endsWith('/listening-events')) {
            expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer test-token')
            const event = JSON.parse(String(init?.body)) as ListeningEventRequest
            sent.push(event)
            const duplicate = accepted.has(event.event_id)
            accepted.set(event.event_id, event)
            if ((failFirstEvent && sent.length === 1) ||
                (failCompleted && event.type === 'completed' && !duplicate)) {
                throw new TypeError('Connection lost')
            }
            return jsonResponse({
                event_id: event.event_id, playback_id: event.playback_id, accepted: true,
            }, duplicate ? 200 : 201)
        }
        if (url.pathname.endsWith('/tracks/track-1')) return jsonResponse(first)
        if (url.pathname.endsWith('/tracks/track-2')) return jsonResponse(second)
        if (url.pathname.endsWith('/tracks')) {
            return jsonResponse({ items: [first, second], total: 2, limit: 100, offset: 0 })
        }
        if (url.pathname.endsWith('/favorites') || url.pathname.endsWith('/history')) {
            return jsonResponse({ items: [], total: 0, limit: 20, offset: 0 })
        }
        throw new Error(`Unexpected request: ${url.pathname}`)
    })
    vi.stubGlobal('fetch', fetchMock)
    return { sent, accepted, fetched }
}

beforeEach(() => {
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => { })
    vi.spyOn(HTMLMediaElement.prototype, 'load').mockImplementation(() => { })
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
})

afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
})

async function openSoundBlind() {
    render(<StrictMode><MemoryRouter initialEntries={['/login']}><App /></MemoryRouter></StrictMode>)
    fireEvent.change(await screen.findByLabelText('Электронная почта'), { target: { value: 'user@example.com' } })
    fireEvent.change(screen.getByLabelText('Пароль'), { target: { value: 'password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Войти' }))
    fireEvent.click(await screen.findByRole('link', { name: 'Sound Blind' }))
    return await screen.findByLabelText('Воспроизведение скрытого трека') as HTMLAudioElement
}

function advance(audio: HTMLAudioElement, position: number) {
    audio.currentTime = position
    fireEvent.timeUpdate(audio)
}

describe('Sound Blind: интеграция с общим плеером', () => {
    it('подбор и раскрытие не создают событие, прогресс и пропуск закрывают одну сессию', async () => {
        const { sent, fetched } = setupApi()
        const audio = await openSoundBlind()
        expect(sent).toHaveLength(0)
        expect(screen.queryByText(first.title)).toBeNull()
        expect(screen.queryByText(first.artist)).toBeNull()
        expect(screen.queryByRole('img', { name: /Первый трек/ })).toBeNull()
        fireEvent.click(screen.getByRole('button', { name: 'Раскрыть трек' }))
        expect(await screen.findByLabelText('Воспроизведение: Первый трек')).toBe(audio)
        expect(sent).toHaveLength(0)

        fireEvent.playing(audio)
        advance(audio, 4)
        fireEvent.pause(audio)
        advance(audio, 5)
        fireEvent.playing(audio)
        audio.currentTime = 8
        fireEvent.seeking(audio)
        fireEvent.timeUpdate(audio)
        fireEvent.seeked(audio)
        advance(audio, 12)
        advance(audio, 16)
        await waitFor(() => expect(sent).toHaveLength(2))
        expect(sent[0]).toMatchObject({ type: 'start', sequence: 0, listened_ms: 0, position_ms: 0 })
        expect(sent[1]).toMatchObject({ type: 'progress', sequence: 1, listened_ms: 12_000, position_ms: 16_000 })
        expect(sent[1].playback_id).toBe(sent[0].playback_id)

        fireEvent.click(screen.getByRole('link', { name: 'История' }))
        await screen.findByText('История прослушивания')
        expect(sent).toHaveLength(2)
        expect(document.querySelector('audio')).toBe(audio)
        fireEvent.click(screen.getByRole('link', { name: 'Sound Blind' }))
        fireEvent.click(screen.getByRole('button', { name: 'Не интересно' }))
        await waitFor(() => expect(audio.getAttribute('src')).toBe(second.audio_url))
        await waitFor(() => expect(sent).toHaveLength(3))
        expect(sent[2]).toMatchObject({
            type: 'stop', sequence: 2, playback_id: sent[0].playback_id,
            listened_ms: 12_000, position_ms: 16_000,
        })
        expect(fetched).toContain('/api/v1/sound-blind/next?exclude_track_id=track-1')
        expect(document.querySelectorAll('audio')).toHaveLength(1)

        fireEvent.playing(audio)
        await waitFor(() => expect(sent).toHaveLength(4))
        expect(sent[3].playback_id).not.toBe(sent[0].playback_id)
        advance(audio, 4)
        fireEvent.click(screen.getByRole('button', { name: 'Выйти из Sound Blind' }))
        await waitFor(() => expect(sent).toHaveLength(5))
        expect(sent[4]).toMatchObject({
            type: 'stop', playback_id: sent[3].playback_id, sequence: 1, listened_ms: 4000,
        })
        fireEvent.ended(audio)
        expect(sent).toHaveLength(5)
    })

    it('раскрытие во время воспроизведения сохраняет позицию, дослушивание и повтор не дублируются', async () => {
        const { sent, accepted } = setupApi({ failFirstEvent: true, failCompleted: true })
        const audio = await openSoundBlind()
        fireEvent.playing(audio)
        advance(audio, 4)
        await waitFor(() => expect(sent).toHaveLength(2))
        expect(sent[1]).toEqual(sent[0])

        fireEvent.click(screen.getByRole('button', { name: 'Раскрыть трек' }))
        expect(await screen.findByLabelText('Воспроизведение: Первый трек')).toBe(audio)
        expect(audio.currentTime).toBe(4)
        expect(audio.getAttribute('src')).toBe(first.audio_url)
        expect(sent).toHaveLength(2)

        for (const position of [12, 16, 20.5]) advance(audio, position)
        fireEvent.ended(audio)
        await waitFor(() => expect(sent).toHaveLength(5))
        expect(sent[3]).toMatchObject({
            type: 'completed', playback_id: sent[0].playback_id,
            sequence: 2, position_ms: 20_000, listened_ms: 20_000,
        })
        expect(sent[4]).toEqual(sent[3])
        fireEvent.click(screen.getByRole('button', { name: 'Выйти из Sound Blind' }))
        fireEvent.ended(audio)
        expect(accepted.size).toBe(3)
        expect(sent).toHaveLength(5)
    })

    it.each(['skip', 'exit'])('засчитывает дослушивание при завершении режима: %s', async (action) => {
        const { sent } = setupApi()
        const audio = await openSoundBlind()
        fireEvent.playing(audio)
        for (const position of [4, 8, 12, 16]) advance(audio, position)
        await waitFor(() => expect(sent).toHaveLength(2))
        fireEvent.click(screen.getByRole('button', {
            name: action === 'skip' ? 'Не нравится' : 'Выйти из Sound Blind',
        }))
        await waitFor(() => expect(sent).toHaveLength(3))
        expect(sent[2]).toMatchObject({
            type: 'completed', playback_id: sent[0].playback_id,
            sequence: 2, position_ms: 16_000, listened_ms: 16_000,
        })
    })

    it('запуск обычного трека с тем же ID завершает скрытое воспроизведение', async () => {
        const { sent } = setupApi()
        const audio = await openSoundBlind()
        fireEvent.playing(audio)
        advance(audio, 4)
        await waitFor(() => expect(sent).toHaveLength(1))
        fireEvent.click(screen.getByRole('link', { name: 'Каталог' }))
        fireEvent.click(await screen.findByRole('link', { name: /Первый трек/ }))
        fireEvent.click(await screen.findByRole('button', { name: 'Воспроизвести' }))
        await waitFor(() => expect(sent).toHaveLength(2))
        expect(sent[1]).toMatchObject({ type: 'stop', playback_id: sent[0].playback_id, listened_ms: 4000 })
        expect(screen.getByLabelText('Воспроизведение: Первый трек')).toBe(audio)
        expect(document.querySelectorAll('audio')).toHaveLength(1)
        expect(audio.currentTime).toBe(0)
        fireEvent.playing(audio)
        await waitFor(() => expect(sent).toHaveLength(3))
        expect(sent[2]).toMatchObject({ type: 'start', sequence: 0, track_id: first.id })
        expect(sent[2].playback_id).not.toBe(sent[0].playback_id)
    })

    it('явный выход скрывает плеер, а повторный вход начинает новую сессию', async () => {
        const { sent, fetched } = setupApi()
        const audio = await openSoundBlind()

        fireEvent.playing(audio)
        advance(audio, 4)

        await waitFor(() => expect(sent).toHaveLength(1))

        fireEvent.click(screen.getByRole('button', {
            name: 'Выйти из Sound Blind',
        }))

        await waitFor(() => expect(sent).toHaveLength(2))

        expect(sent[1]).toMatchObject({
            type: 'stop',
            playback_id: sent[0].playback_id,
            listened_ms: 4000,
        })

        const player = audio.closest<HTMLElement>('.global-audio-player')
        expect(player?.style.display).toBe('none')
        expect(audio.currentTime).toBe(0)

        const nextRequests = fetched.filter(
            url => url.includes('/sound-blind/next')
        ).length

        fireEvent.playing(audio)

        fireEvent.click(screen.getByRole('link', {
            name: 'Sound Blind',
        }))

        const newAudio = await screen.findByLabelText(
            'Воспроизведение скрытого трека'
        ) as HTMLAudioElement

        expect(fetched.filter(
            url => url.includes('/sound-blind/next')
        ).length).toBeGreaterThan(nextRequests)

        expect(newAudio.closest<HTMLElement>(
            '.global-audio-player'
        )?.style.display).not.toBe('none')

        expect(sent).toHaveLength(2)

        fireEvent.playing(newAudio)

        await waitFor(() => expect(sent).toHaveLength(3))

        expect(sent[2]).toMatchObject({
            type: 'start',
            sequence: 0,
        })

        expect(sent[2].playback_id).not.toBe(sent[0].playback_id)
    })
})
