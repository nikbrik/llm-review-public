package com.acme.access

class PremiumAnalyticsTracker {
    fun trackPremiumRoute(contentId: String, user: UserAccess) {
        val tier = if (user.isPremium) "premium" else "free"
        println("route:$contentId:$tier")
    }
}
