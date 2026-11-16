import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const PORT = 8000

const currentDir = path.dirname(fileURLToPath(import.meta.url))
const tracksPath = path.join(currentDir, 'tracks.json')

const users = []
const tokens = new Map()

const tracks = JSON.parse(
    await readFile(tracksPath, 'utf-8'),
)

function sendJson(response, status, data) {
    response.writeHead(status, {
        'Content-Type': 'application/json; charset=utf-8',
        'Access-Control-Allow-Origin': 'http://127.0.0.1:5173',
        'Access-Control-Allow-Credentials': 'true',
    })

    response.end(JSON.stringify(data))
}

function sendError(response, status, code, message, details = {}) {
    sendJson(response, status, {
        error: {
            code,
            message,
            details,
        },
    })
}

function readBody(request) {
    return new Promise((resolve, reject) => {
        let body = ''

        request.on('data', (chunk) => {
            body += chunk
        })

        request.on('end', () => {
            try {
                resolve(body ? JSON.parse(body) : {})
            } catch {
                reject(new Error('INVALID_JSON'))
            }
        })

        request.on('error', reject)
    })
}

function isValidAuthBody(body, minPasswordLength) {
    if (body === null || typeof body !== 'object' || Array.isArray(body)) {return false}

    const {email, password} = body
    if (typeof email !== 'string' || typeof password !== 'string') {return false}

    const passwordLength = [...password].length
    return (
        /^[^\s@]+@[^\s@]+\.[^\s@.]+$/.test(email.trim()) &&
        passwordLength >= minPasswordLength &&
        passwordLength <= 128
    )
}

const server = createServer(async (request, response) => {
    if (request.method === 'OPTIONS') {
        response.writeHead(204, {
            'Access-Control-Allow-Origin': 'http://127.0.0.1:5173',
            'Access-Control-Allow-Credentials': 'true',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Authorization',
        })

        response.end()
        return
    }

    const url = new URL(
        request.url,
        `http://${request.headers.host}`,
    )

    const method = request.method
    const pathname = url.pathname

    try {
        if (method === 'GET' && pathname === '/api/v1/health') {
            sendJson(response, 200, {
                status: 'ok',
                database: 'mock'
            })
            return
        }
        // Регистрация
        if (method === 'POST' && pathname === '/api/v1/auth/register') {
            const body = await readBody(request)

            if (!isValidAuthBody(body, 8)) {
                sendError(
                    response,
                    400,
                    'VALIDATION_ERROR',
                    'Некорректный email или длина пароля'
                )
                return
            }

            const email = body.email.trim().toLowerCase()

            const existingUser = users.find(
                (user) => user.email === email,
            )

            if (existingUser) {
                sendError(
                    response,
                    409,
                    'EMAIL_ALREADY_EXISTS',
                    'Этот email уже зарегистрирован',
                )
                return
            }

            const user = {
                id: randomUUID(),
                email,
                password: body.password,
            }

            users.push(user)

            sendJson(response, 201, {
                id: user.id,
                email: user.email,
            })
            return
        }

        // Вход
        if (method === 'POST' && pathname === '/api/v1/auth/login') {
            const body = await readBody(request)

            if (!isValidAuthBody(body, 1)) {
                sendError(
                    response,
                    400,
                    'VALIDATION_ERROR',
                    'Некорректный email или длина пароля',
                )
                return
            }

            const email = body.email.trim().toLowerCase()

            const user = users.find(
                (item) =>
                    item.email === email &&
                    item.password === body.password,
            )

            if (!user) {
                sendError(
                    response,
                    401,
                    'INVALID_CREDENTIALS',
                    'Неверный email или пароль',
                )
                return
            }

            const accessToken = randomUUID()
            const expiresIn = 3600

            tokens.set(accessToken, {
                userId: user.id,
                expiresAt: Date.now() + expiresIn * 1000,
            })

            sendJson(response, 200, {
                access_token: accessToken,
                token_type: 'Bearer',
                expires_in: expiresIn,
            })
            return
        }

        // Получение профиля
        if (method === 'GET' && pathname === '/api/v1/users/me') {
            const authorization = request.headers.authorization

            if (!authorization?.startsWith('Bearer ')) {
                sendError(
                    response,
                    401,
                    'UNAUTHORIZED',
                    'Отсутствует Bearer-токен',
                )
                return
            }

            const token = authorization.slice(7)
            const tokenData = tokens.get(token)

            if (!tokenData || tokenData.expiresAt <= Date.now()) {
                sendError(
                    response,
                    401,
                    'UNAUTHORIZED',
                    'Токен неверен или истёк',
                )
                return
            }

            const user = users.find(
                (item) => item.id === tokenData.userId,
            )

            if (!user) {
                sendError(
                    response,
                    401,
                    'UNAUTHORIZED',
                    'Пользователь не найден',
                )
                return
            }

            sendJson(response, 200, {
                id: user.id,
                email: user.email,
            })
            return
        }

        // Каталог треков
        if (method === 'GET' && pathname === '/api/v1/tracks') {
            const query = url.searchParams.get('q')?.toLowerCase()
            const genre = url.searchParams.get('genre')

            const limit = Number(url.searchParams.get('limit') ?? 20)
            const offset = Number(url.searchParams.get('offset') ?? 0)

            if (
                !Number.isInteger(limit) ||
                limit < 1 ||
                limit > 100 ||
                !Number.isInteger(offset) ||
                offset < 0
            ) {
                sendError(
                    response,
                    400,
                    'VALIDATION_ERROR',
                    'Некорректные параметры пагинации',
                )
                return
            }

            let filteredTracks = [...tracks]

            if (query) {
                filteredTracks = filteredTracks.filter(
                    (track) =>
                        track.title.toLowerCase().includes(query) ||
                        track.artist.toLowerCase().includes(query) ||
                        track.album.toLowerCase().includes(query),
                )
            }

            if (genre) {
                filteredTracks = filteredTracks.filter(
                    (track) => track.genre === genre,
                )
            }

            const total = filteredTracks.length

            const items = filteredTracks.slice(
                offset,
                offset + limit,
            )

            sendJson(response, 200, {
                items,
                total,
                limit,
                offset,
            })
            return
        }

        sendError(
            response,
            404,
            'NOT_FOUND',
            'Запрашиваемый endpoint не найден',
        )
    } catch (error) {
        if (error.message === 'INVALID_JSON') {
            sendError(
                response,
                400,
                'VALIDATION_ERROR',
                'Некорректный JSON в теле запроса',
            )
            return
        }

        console.error(error)

        sendError(
            response,
            500,
            'INTERNAL_ERROR',
            'Внутренняя ошибка сервера',
        )
    }
})

server.listen(PORT, () => {
    console.log(`Mock API запущен: http://localhost:${PORT}`)
})