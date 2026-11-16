const apiMode = import.meta.env.VITE_API_MODE

export const isMockMode =
    apiMode === 'mock' ||
    (import.meta.env.DEV && apiMode !== 'real' && apiMode !== 'production')
