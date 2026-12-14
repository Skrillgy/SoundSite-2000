import { StrictMode } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import {
    beforeEach,
    describe,
    expect,
    it,
    vi,
} from 'vitest'
import type { Track } from './types/Track'
import App from './App'

const fixtures = vi.hoisted(() => {
    const track = {
        id: 'track-1',
        title: 'Тестовый трек',
        artist: 'Тестовый исполнитель',
        album: null,
        genre: 'Test',
        duration_ms: 180000,
        cover_url: null,
        audio_url: '/api/tracks/track-1/audio',
        license: 'CC BY',
        license_url: 'https://example.com/license',
        source_url: 'https://example.com/track',
    }

    const nextTrack = {
        ...track,
        id: 'track-2',
        title: 'Следующий тестовый трек',
    }

    return {
        track,
        queue: [track, nextTrack],
    }
})

vi.mock('./api/auth', () => ({
    logout: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('./api/health', () => ({
    getApiHealth: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('./pages/Catalog', async () => {
    const { Link } = await import('react-router')

    return {
        default: function MockCatalog() {
            return (
                <section>
                    <h2>Тестовый каталог</h2>
                    <Link to="/tracks/track-1">
                        Открыть тестовый трек
                    </Link>
                </section>
            )
        },
    }
})

vi.mock('./pages/TrackDetail', async () => {
    const { Link } = await import('react-router')

    return {
        default: function MockTrackDetail({
            onPlayTrack,
        }: {
            onPlayTrack?: (track: Track, queue: Track[]) => void
        }) {
            return (
                <section>
                    <h2>Страница тестового трека</h2>

                    <button
                        type="button"
                        onClick={() =>
                            onPlayTrack?.(
                                fixtures.track,
                                fixtures.queue,
                            )
                        }
                    >
                        Воспроизвести тестовый трек
                    </button>

                    <Link to="/">
                        Вернуться в каталог
                    </Link>
                </section>
            )
        },
    }
})

let playCalls = 0
let pauseCalls = 0
let isAudioPaused = true

beforeEach(() => {
    vi.restoreAllMocks()
    playCalls = 0
    pauseCalls = 0
    isAudioPaused = true

    vi.spyOn(HTMLMediaElement.prototype, 'load')
        .mockImplementation(() => {})

    vi.spyOn(HTMLMediaElement.prototype, 'paused', 'get')
        .mockImplementation(() => isAudioPaused)

    vi.spyOn(HTMLMediaElement.prototype, 'play')
        .mockImplementation(() => {
            isAudioPaused = false
            playCalls += 1
            return Promise.resolve()
        })

    vi.spyOn(HTMLMediaElement.prototype, 'pause')
        .mockImplementation(() => {
            isAudioPaused = true
            pauseCalls += 1
        })
})

function renderApp() {
    return render(
        <StrictMode>
            <MemoryRouter initialEntries={['/']}>
                <App />
            </MemoryRouter>
        </StrictMode>,
    )
}

describe('Глобальный аудиоплеер', () => {
    it('сохраняет экземпляр плеера и позицию при навигации', async () => {
        const user = userEvent.setup()

        renderApp()

        await user.click(
            screen.getByRole('link', {
                name: 'Открыть тестовый трек',
            }),
        )

        await user.click(
            screen.getByRole('button', {
                name: 'Воспроизвести тестовый трек',
            }),
        )

        const audio = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        ) as HTMLAudioElement

        expect(playCalls).toBeGreaterThan(0)

        audio.currentTime = 42

        const callsBeforeNavigation = playCalls

        await user.click(
            screen.getByRole('link', {
                name: 'Каталог',
            }),
        )

        expect(
            screen.getByRole('heading', {
                name: 'Тестовый каталог',
            }),
        ).toBeTruthy()

        const audioAfterNavigation = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        )

        expect(audioAfterNavigation).toBe(audio)
        expect(audio.currentTime).toBe(42)
        expect(audio.paused).toBe(false)
        expect(playCalls).toBe(callsBeforeNavigation)

        await user.click(
            screen.getByRole('link', {
                name: 'Открыть тестовый трек',
            }),
        )

        expect(
            screen.getByLabelText(
                'Воспроизведение: Тестовый трек',
            ),
        ).toBe(audio)

        expect(audio.currentTime).toBe(42)
        expect(audio.paused).toBe(false)
        expect(playCalls).toBe(callsBeforeNavigation)

        await user.click(
            screen.getByRole('button', {
                name: 'Следующий',
            }),
        )

        expect(
            await screen.findByLabelText(
                'Воспроизведение: Следующий тестовый трек',
            ),
        ).toBeTruthy()
    })

    it('сохраняет паузу при переходах между страницами', async () => {
        const user = userEvent.setup()

        renderApp()

        await user.click(
            screen.getByRole('link', {
                name: 'Открыть тестовый трек',
            }),
        )

        await user.click(
            screen.getByRole('button', {
                name: 'Воспроизвести тестовый трек',
            }),
        )

        const audio = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        ) as HTMLAudioElement

        expect(audio.paused).toBe(false)

        audio.currentTime = 55
        audio.pause()
        expect(audio.paused).toBe(true)

        const callsBeforeNavigation = playCalls
        const pausesBeforeNavigation = pauseCalls

        await user.click(
            screen.getByRole('link', {
                name: 'Каталог',
            }),
        )

        await user.click(
            screen.getByRole('link', {
                name: 'Открыть тестовый трек',
            }),
        )

        const audioAfterNavigation = screen.getByLabelText(
            'Воспроизведение: Тестовый трек',
        )

        expect(audioAfterNavigation).toBe(audio)
        expect(audio.paused).toBe(true)
        expect(audio.currentTime).toBe(55)
        expect(playCalls).toBe(callsBeforeNavigation)
        expect(pauseCalls).toBe(pausesBeforeNavigation)
    })
})