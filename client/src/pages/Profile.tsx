import { useEffect, useState } from 'react'
import { apiRequest, ApiClientError } from '../api/client'

type ProfileProps = {
    email: string
    accessToken: string
}

function Profile({ email, accessToken }: ProfileProps) {
        const [profileEmail, setProfileEmail] = useState(email)
        const [message, setMessage] = useState('')
            useEffect(() => {
        async function loadProfile() {
            try {
                const user = await apiRequest<{ id: string; email: string }>(
                    '/api/v1/users/me',
                    {
                        token: accessToken,
                    },
                )

                setProfileEmail(user.email)
                setMessage('')
            } catch (error) {
                if (error instanceof ApiClientError) {
                    setMessage(error.message)
                } else {
                    setMessage('Не удалось загрузить профиль')
                }
            }
        }

        loadProfile()
    }, [accessToken])

    return (
        <section className="profile-page">
            <h2>Мой профиль</h2>
            <p>Информация о моем аккаунте</p>

            <h3>Электронная почта</h3>
            <p>{profileEmail}</p>
            {message && <p role="alert">{message}</p>}
        </section>
    )
}

export default Profile