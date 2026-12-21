import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, expect, it, vi } from 'vitest'
import {
    getPopularRecommendations,
    getSimilarRecommendations,
} from '../api/recommendations'
import type { RecommendationItem } from '../api/recommendations'
import type { Track } from '../types/Track'
import RecommendationList from './RecommendationList'

vi.mock('../api/recommendations', () => ({
    getPopularRecommendations: vi.fn(),
    getSimilarRecommendations: vi.fn(),
}))

function makeTrack(id: string, title = `Трек ${id}`): Track {
    return {
        id,
        title,
        artist: 'Исполнитель',
        album: null,
        genre: 'rock',
        duration_ms: 60_000,
        cover_url: null,
        audio_url: `/api/v1/tracks/${id}/audio`,
        license: 'CC BY',
        license_url: '',
        source_url: '',
    }
}

function response(items: RecommendationItem[], total = items.length, offset = 0) {
    return { items, total, limit: 6, offset }
}

const first = makeTrack('first', 'Первый рекомендованный')
const second = makeTrack('second', 'Второй рекомендованный')

beforeEach(() => {
    vi.resetAllMocks()
})

it('запускает популярный трек через общий плеер с очередью рекомендаций', async () => {
    vi.mocked(getPopularRecommendations).mockResolvedValue(response([
        { track: first, score: 4 },
        { track: second, score: 2 },
    ]))
    const onPlayTrack = vi.fn()

    render(
        <MemoryRouter>
            <RecommendationList variant="popular" onPlayTrack={onPlayTrack} />
        </MemoryRouter>,
    )

    fireEvent.click(await screen.findByRole('button', {
        name: 'Слушать: Первый рекомендованный',
    }))

    expect(onPlayTrack).toHaveBeenCalledWith(first, [first, second])
    expect(getPopularRecommendations).toHaveBeenCalledWith(6, 0)
})

it('показывает пустую выдачу похожих треков', async () => {
    vi.mocked(getSimilarRecommendations).mockResolvedValue(response([]))

    render(
        <MemoryRouter>
            <RecommendationList variant="similar" trackId="source" />
        </MemoryRouter>,
    )

    expect(await screen.findByText('Похожих треков пока нет.')).toBeTruthy()
    expect(getSimilarRecommendations).toHaveBeenCalledWith('source', 6, 0)
})

it('повторяет загрузку после ошибки', async () => {
    vi.mocked(getPopularRecommendations)
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce(response([]))

    render(
        <MemoryRouter>
            <RecommendationList variant="popular" />
        </MemoryRouter>,
    )

    expect((await screen.findByRole('alert')).textContent).toContain(
        'Не удалось загрузить рекомендации.',
    )
    fireEvent.click(screen.getByRole('button', {
        name: 'Повторить загрузку рекомендаций',
    }))

    expect(await screen.findByText(
        'Популярные треки появятся после первых дослушиваний.',
    )).toBeTruthy()
    expect(getPopularRecommendations).toHaveBeenCalledTimes(2)
})

it('загружает следующую страницу рекомендаций', async () => {
    const tracks = Array.from({ length: 7 }, (_, index) =>
        makeTrack(String(index + 1)),
    )
    vi.mocked(getPopularRecommendations).mockImplementation(
        async (_limit, offset) => response(
            tracks.slice(offset, offset + 6).map((track) => ({ track, score: 1 })),
            tracks.length,
            offset,
        ),
    )

    render(
        <MemoryRouter>
            <RecommendationList variant="popular" />
        </MemoryRouter>,
    )

    await screen.findByRole('button', { name: 'Слушать: Трек 1' })
    fireEvent.click(screen.getByRole('button', { name: 'Вперед' }))

    expect(await screen.findByRole('button', {
        name: 'Слушать: Трек 7',
    })).toBeTruthy()
    await waitFor(() => {
        expect(getPopularRecommendations).toHaveBeenLastCalledWith(6, 6)
    })
})
