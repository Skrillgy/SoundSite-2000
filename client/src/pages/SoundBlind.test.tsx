import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import SoundBlind from './SoundBlind'
import { getNextSoundBlindTrack } from '../api/soundBlind'
import { getTrackById } from '../api/tracks'
import { addFavorite } from '../api/favorites'
import { getMyPlaylists, addTrackToPlaylist } from '../api/playlists'
import { ApiClientError } from '../api/client'
import type { Track } from '../types/Track'
import type { Playlist } from '../types/Playlist'

vi.mock('../api/soundBlind', () => ({
    getNextSoundBlindTrack: vi.fn(),
}))

vi.mock('../api/tracks', () => ({
    getTrackById: vi.fn(),
}))

vi.mock('../api/favorites', () => ({
    addFavorite: vi.fn(),
}))

vi.mock('../api/playlists', () => ({
    getMyPlaylists: vi.fn(),
    addTrackToPlaylist: vi.fn(),
}))

const track: Track = {
    id: 'track-001',
    title: 'Тестовая композиция',
    artist: 'Тестовый исполнитель',
    album: null,
    genre: 'Rock',
    duration_ms: 180000,
    cover_url: null,
    audio_url: '/api/v1/tracks/track-001/audio',
    license: 'CC BY 4.0',
    license_url: 'https://example.com/license',
    source_url: 'https://example.com/track',
}

const playlist: Playlist = {
    id: '550e8400-e29b-41d4-a716-446655440001',
    owner_id: '550e8400-e29b-41d4-a716-446655440000',
    name: 'Мой плейлист',
    is_public: false,
    created_at: '2026-12-20T10:00:00Z',
    updated_at: '2026-12-20T10:00:00Z',
    track_count: 0,
}

beforeEach(() => {
    vi.resetAllMocks()

    vi.mocked(getNextSoundBlindTrack).mockResolvedValue({
        track_id: track.id,
        audio_url: track.audio_url,
        duration_ms: track.duration_ms,
    })

    vi.mocked(getTrackById).mockResolvedValue(track)
    vi.mocked(addFavorite).mockResolvedValue(undefined)
    vi.mocked(addTrackToPlaylist).mockResolvedValue(undefined)

    vi.mocked(getMyPlaylists).mockResolvedValue({
        items: [playlist],
        total: 1,
        limit: 100,
        offset: 0,
    })
})

function renderSoundBlind() {
    const onStartTrack = vi.fn()
    const onRevealTrack = vi.fn()
    const onStopTrack = vi.fn()

    render(
        <SoundBlind
            accessToken="test-token"
            onStartTrack={onStartTrack}
            onRevealTrack={onRevealTrack}
            onStopTrack={onStopTrack}
            onExit={vi.fn()}
        />
    )

    return {
        onStartTrack,
        onRevealTrack,
        onStopTrack,
    }
}

async function revealTrack() {
    fireEvent.click(
        await screen.findByRole('button', {
            name: 'Раскрыть трек',
        })
    )

    await screen.findByText(track.title)
}

async function choosePlaylist() {
    fireEvent.click(
        screen.getByRole('button', {
            name: 'Добавить в плейлист',
        })
    )

    const select = await screen.findByLabelText('Выберите плейлист')

    fireEvent.change(select, {
        target: { value: playlist.id },
    })
}

describe('Sound Blind: сохранение композиции', () => {
    it('не показывает сохранение до раскрытия', async () => {
        renderSoundBlind()

        await screen.findByRole('button', {
            name: 'Раскрыть трек',
        })

        expect(
            screen.queryByRole('button', {
                name: 'Добавить в избранное',
            })
        ).toBeNull()

        expect(
            screen.queryByRole('button', {
                name: 'Добавить в плейлист',
            })
        ).toBeNull()

        expect(
            screen.queryByRole('button', {
                name: 'Следующий трек',
            })
        ).toBeNull()

        expect(addFavorite).not.toHaveBeenCalled()
        expect(addTrackToPlaylist).not.toHaveBeenCalled()
        expect(getMyPlaylists).not.toHaveBeenCalled()
    })

    it('добавляет трек в избранное без переключения композиции', async () => {
        const { onStopTrack } = renderSoundBlind()

        await revealTrack()

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Добавить в избранное',
            })
        )

        await screen.findByText('Трек добавлен в избранное.')

        expect(addFavorite).toHaveBeenCalledWith(
            track.id,
            'test-token'
        )

        expect(getNextSoundBlindTrack).toHaveBeenCalledTimes(1)
        expect(onStopTrack).not.toHaveBeenCalled()
        expect(screen.getByText(track.title)).toBeTruthy()
    })

    it('обрабатывает повторное добавление в избранное', async () => {
        renderSoundBlind()
        await revealTrack()

        const button = screen.getByRole('button', {
            name: 'Добавить в избранное',
        })

        fireEvent.click(button)
        await screen.findByText('Трек добавлен в избранное.')

        fireEvent.click(button)

        await waitFor(() => {
            expect(addFavorite).toHaveBeenCalledTimes(2)
        })

        await screen.findByText('Трек добавлен в избранное.')
    })

    it('показывает ошибку добавления в избранное', async () => {
        vi.mocked(addFavorite).mockRejectedValueOnce(
            new ApiClientError(500, 'INTERNAL_ERROR', 'Ошибка сервера')
        )

        renderSoundBlind()
        await revealTrack()

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Добавить в избранное',
            })
        )

        await screen.findByText(
            'Не удалось добавить трек в избранное. Попробуйте ещё раз.'
        )

        expect(screen.getByText(track.title)).toBeTruthy()
    })

    it('добавляет трек в выбранный плейлист', async () => {
        const { onStopTrack } = renderSoundBlind()

        await revealTrack()
        await choosePlaylist()

        fireEvent.click(
            screen.getByRole('button', { name: 'Сохранить' })
        )

        await screen.findByText('Трек добавлен в плейлист.')

        expect(getMyPlaylists).toHaveBeenCalledWith(
            100,
            0,
            'test-token'
        )

        expect(addTrackToPlaylist).toHaveBeenCalledWith(
            playlist.id,
            { track_id: track.id },
            'test-token'
        )

        expect(onStopTrack).not.toHaveBeenCalled()
        expect(getNextSoundBlindTrack).toHaveBeenCalledTimes(1)
    })

    it('обрабатывает повторное добавление в плейлист', async () => {
        vi.mocked(addTrackToPlaylist).mockRejectedValueOnce(
            new ApiClientError(
                409,
                'TRACK_ALREADY_IN_PLAYLIST',
                'Трек уже добавлен'
            )
        )

        renderSoundBlind()
        await revealTrack()
        await choosePlaylist()

        fireEvent.click(
            screen.getByRole('button', { name: 'Сохранить' })
        )

        await screen.findByText(
            'Этот трек уже есть в выбранном плейлисте.'
        )

        expect(screen.getByText(track.title)).toBeTruthy()
    })

    it('показывает сообщение при отсутствии плейлистов', async () => {
        vi.mocked(getMyPlaylists).mockResolvedValueOnce({
            items: [],
            total: 0,
            limit: 100,
            offset: 0,
        })

        renderSoundBlind()
        await revealTrack()

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Добавить в плейлист',
            })
        )

        await screen.findByText('У вас пока нет плейлистов.')

        expect(
            screen.queryByRole('button', { name: 'Сохранить' })
        ).toBeNull()
    })

    it('показывает ошибку загрузки плейлистов', async () => {
        vi.mocked(getMyPlaylists).mockRejectedValueOnce(
            new ApiClientError(500, 'INTERNAL_ERROR', 'Ошибка сервера')
        )

        renderSoundBlind()
        await revealTrack()

        fireEvent.click(
            screen.getByRole('button', {
                name: 'Добавить в плейлист',
            })
        )

        await screen.findByText(
            'Не удалось загрузить список плейлистов. Попробуйте ещё раз.'
        )
    })

    it('показывает ошибку сохранения в плейлист', async () => {
        vi.mocked(addTrackToPlaylist).mockRejectedValueOnce(
            new ApiClientError(500, 'INTERNAL_ERROR', 'Ошибка сервера')
        )

        renderSoundBlind()
        await revealTrack()
        await choosePlaylist()

        fireEvent.click(
            screen.getByRole('button', { name: 'Сохранить' })
        )

        await screen.findByText(
            'Не удалось добавить трек в плейлист. Попробуйте ещё раз.'
        )
    })

    it('сбрасывает состояние сохранения при смене композиции', async () => {
        renderSoundBlind()
        await revealTrack()
        await choosePlaylist()

        fireEvent.click(
            screen.getByRole('button', { name: 'Сохранить' })
        )

        await screen.findByText('Трек добавлен в плейлист.')

        vi.mocked(getNextSoundBlindTrack).mockResolvedValueOnce({
            track_id: 'track-002',
            audio_url: '/api/v1/tracks/track-002/audio',
            duration_ms: 200000,
        })

        fireEvent.click(
            screen.getByRole('button', { name: 'Следующий трек' })
        )

        await screen.findByRole('button', {
            name: 'Раскрыть трек',
        })

        expect(getNextSoundBlindTrack).toHaveBeenLastCalledWith(
            'test-token',
            track.id
        )

        expect(
            screen.queryByText('Трек добавлен в плейлист.')
        ).toBeNull()

        expect(
            screen.queryByLabelText('Выберите плейлист')
        ).toBeNull()
    })
})