import type {
    RegisterRequest,
    LoginRequest,
    UserResponse,
    TokenResponse,
} from '../../types/Auth'

import { ApiClientError } from '../client'

type MockUser = {
    id: string
    email: string
    password: string
}

const users: MockUser[] = []
const tokens = new Map<string, { userId: string; expiresAt: number }>()

// c function до const existingUser = users.find((user) => user.email === email) с помощью ИИ (Виновник - Skrillgy)
function validateCredentials(data: LoginRequest, minPasswordLength: number): string {
    const email = data.email.trim().toLowerCase()
    const passwordLength = [...data.password].length

    if (
        !/^[^\s@]+@[^\s@]+\.[^\s@]+$/u.test(email) ||
        passwordLength < minPasswordLength ||
        passwordLength > 128
    ) {
        throw new ApiClientError(
            400,
            'VALIDATION_ERROR',
            'Некорректный email или пароль'
        )
    }

    return email
}

export async function mockRegister(data: RegisterRequest): Promise<UserResponse> {
    const email = validateCredentials(data, 8)
    const existingUser = users.find((user) => user.email === email)

    if (existingUser) {
        throw new ApiClientError(
            409,
            'EMAIL_ALREADY_EXISTS',
            'Этот email уже зарегистрирован',
        )
    }

    const user: MockUser = {
        id: crypto.randomUUID(),
        email: email,
        password: data.password,
    }

    users.push(user)

    return {
        id: user.id,
        email: user.email,
    }
}

export async function mockLogin(
    data: LoginRequest,
): Promise<TokenResponse> {
    const email = validateCredentials(data, 1)
    const user = users.find(
        (item) =>
            item.email === email &&
            item.password === data.password,
    )

    if (!user) {
        throw new ApiClientError(
            401,
            'INVALID_CREDENTIALS',
            'Неверный email или пароль',
        )
    }

    const accessToken = crypto.randomUUID()
    const expiresIn = 3600

    tokens.set(accessToken, {
        userId: user.id,
        expiresAt: Date.now() + expiresIn * 1000,
    })

    return {
        access_token: accessToken,
        token_type: 'Bearer',
        expires_in: expiresIn,
    }
}

export async function mockGetMe(
    token: string,
): Promise<UserResponse> {
    const tokenData = tokens.get(token)

    if (!tokenData || tokenData.expiresAt <= Date.now()) {
        throw new ApiClientError(
            401,
            'UNAUTHORIZED',
            'Токен отсутствует, неверен или истёк',
        )
    }

    const user = users.find(
        (item) => item.id === tokenData.userId,
    )

    if (!user) {
        throw new ApiClientError(
            401,
            'UNAUTHORIZED',
            'Пользователь не найден',
        )
    }

    return {
        id: user.id,
        email: user.email,
    }
}