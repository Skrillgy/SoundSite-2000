import { useState } from "react"
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { apiRequest, ApiClientError } from '../api/client'
import type { LoginRequest, TokenResponse } from '../types/Auth'

type LoginProps = {
    onLogin: (email: string, accessToken: string) => void
}

function Login({ onLogin }: LoginProps) {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [message, setMessage] = useState('')

async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage('')

    try {
        const data: LoginRequest = {
            email,
            password,
        }

        const token = await apiRequest<TokenResponse>(
            '/api/v1/auth/login',
            {
                method: 'POST',
                body: data,
            },
        )

        onLogin(email, token.access_token)
        setMessage('Вход выполнен успешно!')
    } catch (error) {
        if (error instanceof ApiClientError) {
            setMessage(error.message)
        } else {
            setMessage('Не удалось связаться с сервером. Попробуйте позже.')
        }
    }
}

    return (
        <section className="login-page">
            <h2>Вход в Soundsite</h2>
            <p>Войдите в аккаунт для получения доступа к музыке</p>

            <form className="auth-form" onSubmit={handleSubmit}>
                <label htmlFor="email">Электронная почта</label>
                <input
                id="email"
                type="email"
                name="email"
                placeholder="example@mail.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                />

                <label htmlFor="password">Пароль</label>
                <input
                id="password"
                type="password"
                name="password"
                placeholder="Введите пароль"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                />

                <button type="submit">Войти</button>
            </form>

            {message && <p role="status">{message}</p>}

            <p className="auth-switch">
                Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
            </p>
        </section>
    )
}

export default Login