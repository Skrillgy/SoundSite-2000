export type RegisterRequest = {
    email: string
    password: string
}

export type LoginRequest = {
    email: string
    password: string
}

export type UserResponse = {
    id: string
    email: string
}

export type TokenResponse = {
    access_token: string
    token_type: 'Bearer'
    expires_in: number
}