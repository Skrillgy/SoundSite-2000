import { logout, refreshSession, getSessionUser } from './api/auth'
import './App.css'
import {
  NavLink,
  Routes,
  Route,
  Navigate,
  useLocation,
  useNavigate,
} from 'react-router'
import Catalog from './pages/Catalog'
import TrackDetail from './pages/TrackDetail'
import Login from './pages/Login'
import Register from './pages/Register'
import Profile from './pages/Profile'
import MyPlaylists from './pages/MyPlaylists'
import Favorites from './pages/Favorites'
import ListeningHistory from './pages/ListeningHistory'
import SoundBlind from './pages/SoundBlind'
import PlaylistDetail from './pages/PlaylistDetail'
import { getApiHealth } from './api/health'
import { ApiClientError } from './api/client'
import { useEffect, useState } from 'react'
import AudioPlayer from './components/AudioPlayer'
import type { Track } from './types/Track'

type AuthUser = {
  email: string
  accessToken: string
  expiresAt: number
}

type ApiStatus = 'checking' | 'online' | 'offline'

function App() {
  const navigate = useNavigate()
  const location = useLocation()

  const [theme, setTheme] = useState<'lavender' | 'terracotta'>(() => {
    const savedTheme = localStorage.getItem('soundsite-theme')

    return savedTheme === 'terracotta' ? 'terracotta' : 'lavender'
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('soundsite-theme', theme)
  }, [theme])

  function toggleTheme() {
    setTheme(theme === 'lavender' ? 'terracotta' : 'lavender')
  }

  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null)
  const [isRestoringSession, setIsRestoringSession] = useState(true)
  const [authMessage, setAuthMessage] = useState<string | null>(null)
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')

  const [currentTrack, setCurrentTrack] = useState<Track | null>(null)
  const [playbackQueue, setPlaybackQueue] = useState<Track[]>([])
  const [autoPlayRequest, setAutoPlayRequest] = useState(0)
  const [soundBlindActive, setSoundBlindActive] = useState(false)
  const [soundBlindStopRequest, setSoundBlindStopRequest] = useState(0)
  const [soundBlindWaiting, setSoundBlindWaiting] = useState(false)
  const [soundBlindRevealed, setSoundBlindRevealed] = useState(false)
  const [playbackSelection, setPlaybackSelection] = useState(0)

  function handlePlayTrack(track: Track, queue: Track[]) {
    setSoundBlindActive(false)
    setSoundBlindWaiting(false)
    setPlaybackSelection((selection) => selection + 1)
    setPlaybackQueue(queue)
    setCurrentTrack(track)
    setAutoPlayRequest((request) => request + 1)
  }

  function handleSoundBlindTrack(track: Track) {
    setSoundBlindActive(true)
    setSoundBlindWaiting(false)
    setSoundBlindRevealed(false)
    setPlaybackSelection((selection) => selection + 1)
    setPlaybackQueue([])
    setCurrentTrack(track)
  }

  function handleSoundBlindStop() {
    setSoundBlindWaiting(true)
    setSoundBlindStopRequest((request) => request + 1)
  }

  function handleSoundBlindReveal(track: Track) {
    setSoundBlindRevealed(true)
    setCurrentTrack((current) =>
      current?.id === track.id ? track : current,
    )
  }

  function handleSoundBlindExit() {
    if (soundBlindActive) handleSoundBlindStop()
    setSoundBlindActive(false)
    setSoundBlindRevealed(false)
    navigate('/')
  }

  function handleGlobalTrackChange(track: Track) {
    setSoundBlindActive(false)
    setCurrentTrack(track)
    setAutoPlayRequest((request) => request + 1)

    if (location.pathname.startsWith('/tracks/')) {
      navigate(
        `/tracks/${encodeURIComponent(track.id)}`,
        {
          replace: true,
          state: { queue: playbackQueue },
        },
      )
    }
  }

  useEffect(() => {
    let active = true

    getApiHealth()
      .then(() => {
        if (active) setApiStatus('online')
      })
      .catch(() => {
        if (active) setApiStatus('offline')
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true

    async function restoreSession() {
      try {
        const token = await refreshSession()

        if (!active) return

        const expiresAt = Date.now() + token.expires_in * 1000

        const user = await getSessionUser(token.access_token)

        if (!active) return

        setCurrentUser({
          email: user.email,
          accessToken: token.access_token,
          expiresAt
        })

        setAuthMessage(null)
      } catch (error) {
        if (!active) return

        if (!(error instanceof ApiClientError && error.status === 401)) {
          setAuthMessage('Не удалось восстановить сессию.')
        }
      } finally {
        if (active) {
          setIsRestoringSession(false)
        }
      }
    }

    void restoreSession()

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    async function handleUnauthorized() {
      setCurrentUser(null)
      setSoundBlindActive(false)
      setCurrentTrack(null)
      setPlaybackQueue([])
      setAuthMessage('Сессия истекла. Пожалуйста, войдите снова.')

      try {
        await logout()
      } catch {
        // Сессия уже недействительна, продолжаем выход локально.
      }
    }

    window.addEventListener('soundsite:unauthorized', handleUnauthorized)

    return () => {
      window.removeEventListener('soundsite:unauthorized', handleUnauthorized)
    }
  }, [])

  useEffect(() => {
    if (!currentUser) return

    const session = currentUser

    let active = true
    let refreshTimer: ReturnType<typeof setTimeout> | undefined

    async function renewSession() {
      try {
        const token = await refreshSession()

        if (!active) return

        setCurrentUser({
          email: session.email,
          accessToken: token.access_token,
          expiresAt: Date.now() + token.expires_in * 1000
        })
      } catch (error) {
        if (!active) return

        if (error instanceof ApiClientError && error.status === 401) {
          window.dispatchEvent(
            new Event('soundsite:unauthorized')
          )
          return
        }

        // При сетевом сбое повторяем запрос до истечения токена.
        const remainingMs = session.expiresAt - Date.now()

        if (remainingMs <= 100) return

        refreshTimer = setTimeout(
          renewSession,
          Math.min(10_000, Math.floor(remainingMs / 2))
        )
      }
    }

    const remainingMs = session.expiresAt - Date.now()

    // Не планируем продление, если осталось 60 секунд или меньше.
    if (remainingMs <= 60_000) return

    // Продлеваем сессию за 60 секунд до истечения access-токена.
    refreshTimer = setTimeout(
      renewSession,
      remainingMs - 60_000
    )

    return () => {
      active = false
      clearTimeout(refreshTimer)
    }
  }, [currentUser])

  if (isRestoringSession) {
    return (
      <main className="app-content" aria-busy="true">
        <p role="status">Восстановление сессии...</p>
      </main>
    )
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>Soundsite 2000</h1>
        <nav>
          <NavLink to="/" end>
            Каталог
          </NavLink>

          {currentUser && (
            <NavLink to="/favorites">
              Избранное
            </NavLink>
          )}

          {currentUser && (
            <NavLink to="/history">
              История
            </NavLink>
          )}

          {currentUser && (
            <NavLink to="/sound-blind">
              Sound Blind
            </NavLink>
          )}

          {currentUser ? (
            <>
              <span>{currentUser.email}</span>

              <NavLink to="/playlists">Мои плейлисты</NavLink>

              <NavLink to="/profile">Профиль</NavLink>

              <button
                type="button"
                className="logout-button"
                onClick={async () => {
                  try {
                    await logout()
                    setCurrentUser(null)
                    setCurrentTrack(null)
                    setSoundBlindActive(false)
                    setPlaybackQueue([])
                  } catch {
                    window.alert('Не удалось выйти из аккаунта. Попробуйте ещё раз.')
                  }
                }}
              >
                Выйти
              </button>
            </>
          ) : (
            <NavLink to="/login">Вход</NavLink>
          )}

          <span
            className={`api-status api-status--${apiStatus}`}
            title="Состояние подключения клиента к API"
          >
            {apiStatus === 'online'
              ? 'API доступен'
              : apiStatus === 'offline'
                ? 'API недоступен'
                : 'Проверка API'}
          </span>

          <button
            type="button"
            className="theme-toggle"
            onClick={toggleTheme}
            aria-label="Сменить тему оформления"
          >
            {theme === 'lavender' ? 'Лавандовая' : 'Терракотовая'}
          </button>
        </nav>
      </header>

      <main className="app-content">
        {authMessage && (
          <p className="catalog-error" role="alert">
            {authMessage}
          </p>
        )}
        <Routes>
          <Route
            path="/"
            element={
              <Catalog
                key={currentUser?.accessToken ?? 'guest'}
                accessToken={currentUser?.accessToken}
                onPlayTrack={handlePlayTrack}
              />
            }
          />

          <Route
            path="/tracks/:id"
            element={
              <TrackDetail
                onPlayTrack={handlePlayTrack}
                onSessionExpired={
                  currentUser
                    ? () => window.dispatchEvent(
                      new Event('soundsite:unauthorized')
                    )
                    : undefined
                }
              />
            }
          />

          <Route
            path="/login"
            element={
              <Login
                onLogin={(email, token) => {
                  setAuthMessage(null)
                  setCurrentUser({
                    email,
                    accessToken: token.access_token,
                    expiresAt: Date.now() + token.expires_in * 1000,
                  })
                }}
              />
            }
          />

          <Route
            path="/register"
            element={<Register />}
          />

          <Route
            path="/profile"
            element={
              currentUser ? (
                <Profile accessToken={currentUser.accessToken} />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />

          <Route
            path="/playlists"
            element={
              currentUser ? (
                <MyPlaylists
                  key={currentUser.accessToken}
                  accessToken={currentUser.accessToken}
                />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />

          <Route
            path="/favorites"
            element={
              currentUser ? (
                <Favorites
                  key={currentUser.accessToken}
                  accessToken={currentUser.accessToken}
                />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />
          <Route
            path="/history"
            element={
              currentUser ? (
                <ListeningHistory
                  key={currentUser.accessToken}
                  accessToken={currentUser.accessToken}
                />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />

          <Route
            path="/sound-blind"
            element={
              currentUser ? null : <Navigate to="/login" replace />
            }
          />
          <Route
            path="/playlists/:id"
            element={
              <PlaylistDetail
                accessToken={currentUser?.accessToken}
                onPlayTrack={handlePlayTrack}
                onSessionExpired={
                  currentUser
                    ? () => window.dispatchEvent(
                      new Event('soundsite:unauthorized')
                    )
                    : undefined
                }
              />
            }
          />
        </Routes>

        {currentUser && (
          soundBlindActive || location.pathname === '/sound-blind'
        ) && (
            <div hidden={location.pathname !== '/sound-blind'}>
              <SoundBlind
                key={currentUser.email}
                accessToken={currentUser.accessToken}
                onStartTrack={handleSoundBlindTrack}
                onRevealTrack={handleSoundBlindReveal}
                onStopTrack={handleSoundBlindStop}
                onExit={handleSoundBlindExit}
              />
            </div>
          )}
      </main>

      {currentTrack && (
        <div
          className="global-audio-player"
          style={
            soundBlindWaiting
              ? { display: 'none' }
              : undefined
          }
        >
          <AudioPlayer
            key={currentUser?.email ?? 'guest'}
            track={currentTrack}
            blindMode={soundBlindActive && !soundBlindRevealed}
            stopRequest={soundBlindStopRequest}
            selectionId={playbackSelection}
            suspended={soundBlindWaiting}
            queue={playbackQueue}
            accessToken={currentUser?.accessToken}
            onTrackChange={handleGlobalTrackChange}
            autoPlayRequest={soundBlindActive || soundBlindWaiting ? null : autoPlayRequest}
            onSessionExpired={
              currentUser
                ? () => window.dispatchEvent(
                  new Event('soundsite:unauthorized')
                )
                : undefined
            }
          />
        </div>
      )}
    </div>
  )
}

export default App
