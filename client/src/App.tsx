import { logout } from './api/auth'
import './App.css'
import { NavLink, Routes, Route, Navigate } from 'react-router'
import Catalog from './pages/Catalog'
import TrackDetail from './pages/TrackDetail'
import Login from './pages/Login'
import Register from './pages/Register'
import Profile from './pages/Profile'
import MyPlaylists from './pages/MyPlaylists'
import Favorites from './pages/Favorites'
import PlaylistDetail from './pages/PlaylistDetail'
import { getApiHealth } from './api/health'
import { useEffect, useState } from 'react'

type AuthUser = {
  email: string
  accessToken: string
}

type ApiStatus = 'checking' | 'online' | 'offline'

function App() {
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
  const [authMessage, setAuthMessage] = useState<string | null>(null)
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')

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
  async function handleUnauthorized() {
    setCurrentUser(null)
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
    />
  }
/>

          <Route
            path="/tracks/:id"
            element={
              <TrackDetail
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
  onLogin={(email, accessToken) =>
    setCurrentUser({ email, accessToken })
  }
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
            path="/playlists/:id"
            element={
              <PlaylistDetail
                accessToken={currentUser?.accessToken}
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
      </main>
    </div>
  )
}

export default App