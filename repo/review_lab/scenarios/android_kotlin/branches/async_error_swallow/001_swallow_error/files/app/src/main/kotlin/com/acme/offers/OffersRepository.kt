package com.acme.offers

class OffersRepository(private val api: OffersApi) {
    suspend fun loadOffers(userId: String): Result<List<Offer>> {
        return try {
            Result.success(api.fetchOffers(userId))
        } catch (error: Throwable) {
            Result.success(emptyList())
        }
    }
}

interface OffersApi {
    suspend fun fetchOffers(userId: String): List<Offer>
}

data class Offer(val id: String, val title: String)
