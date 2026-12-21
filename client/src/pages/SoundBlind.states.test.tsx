import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { ApiClientError } from '../api/client'
import { getNextSoundBlindTrack } from '../api/soundBlind'
import { getTrackById } from '../api/tracks'
import SoundBlind from './SoundBlind'

vi.mock('../api/soundBlind', () => ({ getNextSoundBlindTrack: vi.fn() }))
vi.mock('../api/tracks', () => ({ getTrackById: vi.fn() }))

const next = vi.mocked(getNextSoundBlindTrack)
const empty = new ApiClientError(404, 'SOUND_BLIND_NO_TRACKS', 'Нет треков')
const song = { track_id: 'one', audio_url: '/one/audio', duration_ms: 90000 }

beforeEach(() => {
    vi.resetAllMocks()
    next.mockResolvedValue(song)
})

function openPage() {
    const start = vi.fn()

    render(
        <SoundBlind
            accessToken="token"
            onStartTrack={start}
            onStopTrack={vi.fn()}
            onRevealTrack={vi.fn()}
            onExit={vi.fn()}
        />
    )

    return start
}

it('позволяет повторить запрос при пустом каталоге', async () => {
    next.mockRejectedValueOnce(empty)
    const start = openPage()
    expect((await screen.findByRole('alert')).textContent).toContain('Нет доступных композиций')
    expect(start).not.toHaveBeenCalled()
    fireEvent.click(screen.getByText('Повторить'))
    await screen.findByRole('button', { name: 'Раскрыть трек' })
    expect(start).toHaveBeenCalledTimes(1)
})

it('возвращает единственный трек только после явного перезапуска', async () => {
    next.mockResolvedValueOnce(song).mockRejectedValueOnce(empty)
    const start = openPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Не нравится' }))
    const restart = await screen.findByText('Начать заново')
    expect(next).toHaveBeenLastCalledWith('token', 'one')
    expect(start).toHaveBeenCalledTimes(1)
    fireEvent.click(restart)
    await screen.findByRole('button', { name: 'Раскрыть трек' })
    expect(next).toHaveBeenLastCalledWith('token', undefined)
    expect(start).toHaveBeenCalledTimes(2)
})

it('повторяет раскрытие после ошибки без нового подбора', async () => {
    vi.mocked(getTrackById).mockRejectedValueOnce(new Error()).mockResolvedValueOnce({
        id: 'one', title: 'Moon', artist: 'Echo', album: null, genre: 'pop',
        cover_url: null, audio_url: song.audio_url, duration_ms: song.duration_ms,
        license: 'CC BY', license_url: '/license', source_url: '/source',
    })
    const start = openPage()
    const reveal = await screen.findByRole('button', { name: 'Раскрыть трек' })
    fireEvent.click(reveal)
    await screen.findByRole('alert')
    expect(screen.queryByText('Moon')).toBeNull()
    fireEvent.click(reveal)
    await screen.findByText('Moon')
    expect(start).toHaveBeenCalledTimes(1)
    expect(next).toHaveBeenCalledTimes(1)
})
