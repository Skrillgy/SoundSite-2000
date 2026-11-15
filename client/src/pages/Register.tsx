import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { apiRequest, ApiClientError } from '../api/client'
import type { RegisterRequest, UserResponse } from '../types/Auth'

function Register() {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [confirmPassword, setConfirmPassword] = useState('')
    const [message, setMessage] = useState('')

        async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()
        setMessage('')

        if (password !== confirmPassword) {
            setMessage('Введенные пароли не совпадают')
            return
        }

        try {
            const data: RegisterRequest = {
                email,
                password,
            }

            const user = await apiRequest<UserResponse>(
                '/api/v1/auth/register',
                {
                    method: 'POST',
                    body: data,
                },
            )

            setMessage(`Регистрация успешна! Ваш email: ${user.email}`)
        } catch (error) {
            if (error instanceof ApiClientError) {
                setMessage(error.message)
            } else {
                setMessage('Не удалось связаться с сервером. Попробуйте позже.')
            }
        }
    }

    return (
        <section className="register-page">
            <h2>Регистрация в Soundsite</h2>
            <p>Создайте аккаунт, чтобы пользоваться сервисом</p>

            <form
              className="auth-form"
              onSubmit={handleSubmit}
            >
              <label htmlFor="register-email">Электронная почта</label>
              <input
                id="register-email"
                type="email"
                name="email"
                placeholder="example@mail.com"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />

              <label htmlFor="register-password">Пароль</label>
              <input
                id="register-password"
                type="password"
                name="password"
                placeholder="Придумайте пароль"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />

              <label htmlFor="confirm-password">Подтвердите пароль</label>
              <input
                id="confirm-password"
                type="password"
                name="confirmPassword"
                placeholder="Повторите пароль"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                required
              />

              <button type="submit">Зарегистрироваться</button>
            </form>

            {message && <p role="status">{message}</p>}
            <p className="auth-switch">
              Уже есть аккаунт? <Link to="/login">Войти</Link>
            </p>
        </section>
    )
}

export default Register