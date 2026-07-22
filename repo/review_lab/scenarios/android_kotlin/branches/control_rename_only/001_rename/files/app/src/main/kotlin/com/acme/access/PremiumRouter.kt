package com.acme.access

class PremiumRouter(private val screenRouter: ScreenRouter) {
    fun route(destination: Destination, user: UserAccess) {
        routePremiumAccess(destination.contentId, user.isPremium)
    }

    private fun routePremiumAccess(contentId: String, isPremium: Boolean) {
        if (isPremium) {
            screenRouter.openPremiumContent(contentId)
        } else {
            screenRouter.showPaywall(contentId)
        }
    }
}

data class UserAccess(val isPremium: Boolean)

data class Destination(val contentId: String)

interface ScreenRouter {
    fun openPremiumContent(contentId: String)
    fun showPaywall(contentId: String)
}
