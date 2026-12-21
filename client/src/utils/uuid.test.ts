import { afterEach, expect, it, vi } from 'vitest'
import { createUuid } from './uuid'

afterEach(() => {
    vi.unstubAllGlobals()
})

it('использует встроенный randomUUID, когда он доступен', () => {
    const randomUUID = vi.fn(() => 'built-in-uuid')
    vi.stubGlobal('crypto', { randomUUID })

    expect(createUuid()).toBe('built-in-uuid')
    expect(randomUUID).toHaveBeenCalledTimes(1)
})

it('создаёт RFC 4122 UUID через getRandomValues без randomUUID', () => {
    vi.stubGlobal('crypto', {
        getRandomValues: (bytes: Uint8Array) => {
            bytes.forEach((_, index) => { bytes[index] = index })
            return bytes
        },
    })

    expect(createUuid()).toBe('00010203-0405-4607-8809-0a0b0c0d0e0f')
})
