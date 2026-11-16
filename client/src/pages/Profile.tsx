import { useEffect, useState } from 'react'
import { apiRequest, ApiClientError } from '../api/client'
import type { UserResponse } from '../types/Auth'

type ProfileProps = {accessToken: string}

function Profile({ accessToken }: ProfileProps) {
  const [profile, setProfile] = useState<UserResponse | null>(null)
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true

    async function loadProfile() {
      try {
        const user = await apiRequest<UserResponse>('/users/me', {token: accessToken})

        if (active) {setProfile(user)}
      } catch (error) {
        if (active) {
          setMessage(
            error instanceof ApiClientError
              ? error.message
              : 'Не удалось загрузить профиль'
          )
        }
      }
    }

    void loadProfile()

    return () => {active = false}
  }, [accessToken])

  return (
    <section className="profile-page">
      <h2>Мой профиль</h2>
      <p>Информация о моем аккаунте</p>

      {message ? (
        <p role="alert">{message}</p>
      ) : profile ? (
        <>
          <h3>Электронная почта</h3>
          <p>{profile.email}</p>
        </>
      ) : (
        <p role="status">Загрузка профиля…</p>
      )}
    </section>
  )
}

export default Profile