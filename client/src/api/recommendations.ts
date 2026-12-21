import { apiRequest } from './client'
import type { PaginationRequest } from '../types/Api'
import type { Track } from '../types/Track'

export type RecommendationItem = {
    track: Track
    score: number
}

export type RecommendationResponse = PaginationRequest<RecommendationItem>

function recommendationParams(limit: number, offset: number) {
    return new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
    })
}

export function getPopularRecommendations(
    limit = 6,
    offset = 0,
): Promise<RecommendationResponse> {
    return apiRequest<RecommendationResponse>(
        `/recommendations/popular?${recommendationParams(limit, offset)}`,
    )
}

export function getSimilarRecommendations(
    trackId: string,
    limit = 6,
    offset = 0,
): Promise<RecommendationResponse> {
    return apiRequest<RecommendationResponse>(
        `/tracks/${encodeURIComponent(trackId)}/similar?${recommendationParams(limit, offset)}`,
    )
}
