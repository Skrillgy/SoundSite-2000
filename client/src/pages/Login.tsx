import { useState } from "react"
import type { FormEvent } from 'react'
import { Link } from 'react-router'

type LoginProps = {
    onLogin: (email: string) => void
}

function Login({ onLogin }: LoginProps) {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [message, setMessage] = useState('')

    function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()
        onLogin(email)
        setMessage('Форма заполнена. Отправка на сервер еще не подключена')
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