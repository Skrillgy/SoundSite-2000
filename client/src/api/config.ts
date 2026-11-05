const apiMode = import.meta.env.VITE_API_MODE

export const isMockMode = apiMode !== 'production' && apiMode !== 'real'