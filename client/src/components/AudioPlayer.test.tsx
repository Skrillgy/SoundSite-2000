import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { sendListeningEvent } from '../api/listening'
import type { Track } from '../types/Track'
import AudioPlayer from './AudioPlayer'

vi.mock('../api/listening', () => ({
    sendListeningEvent: vi.fn(),
}))

const track: Track = {
    id: 'track-1',
    title: 'Тестовый трек',
    artist: 'Тестовый исполнитель',
    album: null,
    genre: 'Test',
    duration_ms: 180000,
    cover_url: null,
    audio_url: '/api/v1/tracks/track-1/audio',
    license: 'CC BY',
    license_url: 'https://example.com/license',
    source_url: 'https://example.com/track',
}

beforeEach(() => {
    vi.restoreAllMocks()
    vi.mocked(sendListeningEvent).mockReset().mockResolvedValue({
        event_id: 'event-1',
        playback_id: 'playback-1',
        accepted: true,
    })
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {})
})

describe('AudioPlayer и продление сессии', () => {
    it('использует новый токен для событий, сохраняя тот же элемент audio', async () => {
        const { rerender } = render(
            <AudioPlayer track={track} accessToken="old-token" />,
        )
        const audio = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        ) as HTMLAudioElement

        fireEvent.playing(audio)
        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledWith(
                expect.objectContaining({ type: 'start' }),
                'old-token',
            )
        })

        audio.currentTime = 4
        fireEvent.timeUpdate(audio)
        rerender(<AudioPlayer track={track} accessToken="new-token" />)

        expect(
            screen.getByLabelText('Воспроизведение: Тестовый трек'),
        ).toBe(audio)
        expect(audio.currentTime).toBe(4)

        audio.currentTime = 8
        fireEvent.timeUpdate(audio)
        audio.currentTime = 12
        fireEvent.timeUpdate(audio)
        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledWith(
                expect.objectContaining({ type: 'progress' }),
                'new-token',
            )
        })
    })
        it('отправляет отложенный stop предыдущего трека с обновлённым токеном', async () => {
        let releaseStart = () => {}
        vi.mocked(sendListeningEvent).mockImplementationOnce(
            () => new Promise((resolve) => {
                releaseStart = () => resolve({
                    event_id: 'event-1',
                    playback_id: 'playback-1',
                    accepted: true,
                })
            }),
        )

        const nextTrack: Track = {
            ...track,
            id: 'track-2',
            title: 'Второй трек',
            audio_url: '/api/v1/tracks/track-2/audio',
        }

        const { rerender } = render(
            <AudioPlayer track={track} accessToken="old-token" />,
        )
        const audio = screen.getByLabelText('Воспроизведение: Тестовый трек')
        fireEvent.playing(audio)

        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledWith(
                expect.objectContaining({ type: 'start', track_id: track.id }),
                'old-token',
            )
        })

        rerender(<AudioPlayer track={nextTrack} accessToken="old-token" />)
        expect(sendListeningEvent).toHaveBeenCalledTimes(1)
        rerender(<AudioPlayer track={nextTrack} accessToken="new-token" />)

        releaseStart()
        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenNthCalledWith(
                2,
                expect.objectContaining({
                    type: 'stop',
                    track_id: track.id,
                    sequence: 1,
                }),
                'new-token',
            )
        })
    })

    it('закрывает активное воспроизведение при размонтировании', async () => {
        const { unmount } = render(
            <AudioPlayer track={track} accessToken="access-token" />,
        )
        const audio = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        ) as HTMLAudioElement

        fireEvent.playing(audio)
        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledWith(
                expect.objectContaining({ type: 'start' }),
                'access-token',
            )
        })

        audio.currentTime = 4
        unmount()

        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledWith(
                expect.objectContaining({
                    type: 'stop',
                    track_id: track.id,
                    sequence: 1,
                    position_ms: 4000,
                }),
                'access-token',
            )
        })
    })

    it('сохраняет токен для очереди событий при немедленном размонтировании', async () => {
        const { unmount } = render(
            <AudioPlayer track={track} accessToken="access-token" />,
        )
        const audio = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        ) as HTMLAudioElement

        fireEvent.playing(audio)
        unmount()

        await waitFor(() => {
            expect(sendListeningEvent).toHaveBeenCalledTimes(2)
        })
        expect(sendListeningEvent).toHaveBeenNthCalledWith(
            1,
            expect.objectContaining({ type: 'start', sequence: 0 }),
            'access-token',
        )
        expect(sendListeningEvent).toHaveBeenNthCalledWith(
            2,
            expect.objectContaining({ type: 'stop', sequence: 1 }),
            'access-token',
        )
    })
})
