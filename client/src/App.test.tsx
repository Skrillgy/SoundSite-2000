import { StrictMode } from 'react'
import { act, fireEvent, render, screen } from '@testing-library/react'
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
import type { TokenResponse } from './types/Auth'
import { refreshSession, getSessionUser } from './api/auth'
import { ApiClientError } from './api/client'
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
    refreshSession: vi.fn(),
    getSessionUser: vi.fn(),
}))

vi.mock('./api/health', () => ({
    getApiHealth: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('./pages/Login', () => ({
    default: function MockLogin({
        onLogin,
    }: {
        onLogin: (email: string, token: TokenResponse) => void
    }) {
        return (
            <button
                type="button"
                onClick={() =>
                    onLogin('user@example.com', {
                        access_token: 'old-token',
                        token_type: 'Bearer',
                        expires_in: 100,
                    })
                }
            >
                Тестовый вход
            </button>
        )
    },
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
    vi.mocked(refreshSession)
        .mockReset()
        .mockRejectedValue(
            new ApiClientError(
                401,
                'UNAUTHORIZED',
                'Требуется авторизация'
            )
        )
    vi.mocked(getSessionUser).mockReset()
    playCalls = 0
    pauseCalls = 0
    isAudioPaused = true

    vi.spyOn(HTMLMediaElement.prototype, 'load')
        .mockImplementation(() => { })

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

async function renderApp(initialEntry = '/') {
    const result = render(
        <StrictMode>
            <MemoryRouter initialEntries={[initialEntry]}>
                <App />
            </MemoryRouter>
        </StrictMode>,
    )

    await act(async () => {
        await Promise.resolve()
    })

    return result
}

describe('Глобальный аудиоплеер', () => {
    it('сохраняет экземпляр плеера и позицию при навигации', async () => {
        const user = userEvent.setup()

        await renderApp()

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

        await renderApp()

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

    it('продлевает сессию без перезапуска и потери позиции воспроизведения', async () => {
        vi.useFakeTimers()

        try {
            await renderApp('/login')

            vi.mocked(refreshSession)
                .mockClear()
                .mockResolvedValue({
                    access_token: 'new-token',
                    token_type: 'Bearer',
                    expires_in: 100,
                })

            fireEvent.click(
                screen.getByRole('button', { name: 'Тестовый вход' }),
            )
            fireEvent.click(
                screen.getByRole('link', { name: 'Каталог' }),
            )
            fireEvent.click(
                screen.getByRole('link', {
                    name: 'Открыть тестовый трек',
                }),
            )
            fireEvent.click(
                screen.getByRole('button', {
                    name: 'Воспроизвести тестовый трек',
                }),
            )

            const audio = screen.getByLabelText(
                'Воспроизведение: Тестовый трек',
            ) as HTMLAudioElement
            audio.currentTime = 42

            const playsBeforeRefresh = playCalls
            const pausesBeforeRefresh = pauseCalls

            await act(async () => {
                await vi.advanceTimersByTimeAsync(39_999)
            })
            expect(refreshSession).not.toHaveBeenCalled()

            await act(async () => {
                await vi.advanceTimersByTimeAsync(1)
            })

            expect(refreshSession).toHaveBeenCalledTimes(1)
            expect(refreshSession).toHaveBeenCalledWith()
            expect(
                screen.getByLabelText('Воспроизведение: Тестовый трек'),
            ).toBe(audio)
            expect(audio.currentTime).toBe(42)
            expect(audio.paused).toBe(false)
            expect(playCalls).toBe(playsBeforeRefresh)
            expect(pauseCalls).toBe(pausesBeforeRefresh)
        } finally {
            vi.useRealTimers()
        }
    })
    it('повторяет refresh до истечения токена, если осталось меньше секунды', async () => {
        vi.useFakeTimers()

        try {
            await renderApp('/login')

            vi.mocked(refreshSession)
                .mockClear()
                .mockImplementationOnce(
                    () => new Promise((_, reject) => {
                        setTimeout(
                            () => reject(new Error('Network error')),
                            59_500,
                        )
                    }),
                )
                .mockResolvedValueOnce({
                    access_token: 'new-token',
                    token_type: 'Bearer',
                    expires_in: 100,
                })

            fireEvent.click(
                screen.getByRole('button', { name: 'Тестовый вход' }),
            )

            await act(async () => {
                await vi.advanceTimersByTimeAsync(99_500)
            })

            expect(refreshSession).toHaveBeenCalledTimes(1)

            await act(async () => {
                await vi.advanceTimersByTimeAsync(250)
            })

            expect(refreshSession).toHaveBeenCalledTimes(2)
            expect(refreshSession).toHaveBeenLastCalledWith()
        } finally {
            vi.useRealTimers()
        }
    })
})

describe('Восстановление авторизации', () => {
    it('восстанавливает пользователя после загрузки страницы', async () => {
        vi.mocked(refreshSession).mockResolvedValue({
            access_token: 'restored-token',
            token_type: 'Bearer',
            expires_in: 3600,
        })

        vi.mocked(getSessionUser).mockResolvedValue({
            id: 'user-id',
            email: 'user@example.com',
        })

        await renderApp()

        expect(getSessionUser).toHaveBeenCalledWith(
            'restored-token',
        )

        expect(
            screen.getByText('user@example.com'),
        ).toBeTruthy()

        expect(
            screen.getByRole('button', { name: 'Выйти' }),
        ).toBeTruthy()
    })

    it('оставляет пользователя гостем при отсутствии сессии', async () => {
        await renderApp('/profile')

        expect(
            screen.getByRole('button', {
                name: 'Тестовый вход',
            }),
        ).toBeTruthy()

        expect(
            screen.queryByText(
                'Сессия истекла. Пожалуйста, войдите снова.',
            ),
        ).toBeNull()
    })

    it('не планирует refresh при оставшемся сроке не более 60 секунд', async () => {
        vi.useFakeTimers()

        try {
            vi.mocked(refreshSession).mockResolvedValue({
                access_token: 'last-token',
                token_type: 'Bearer',
                expires_in: 60,
            })

            vi.mocked(getSessionUser).mockResolvedValue({
                id: 'user-id',
                email: 'user@example.com',
            })

            await renderApp()

            vi.mocked(refreshSession).mockClear()

            await act(async () => {
                await vi.advanceTimersByTimeAsync(60_000)
            })

            expect(refreshSession).not.toHaveBeenCalled()
        } finally {
            vi.useRealTimers()
        }
    })
})