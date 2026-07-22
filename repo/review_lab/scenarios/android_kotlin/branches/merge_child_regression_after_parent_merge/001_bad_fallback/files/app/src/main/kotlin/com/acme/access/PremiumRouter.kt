package com.acme.access

class PremiumRouter(
    private val screenRouter: ScreenRouter,
    private val flags: ExperimentFlags,
) {
    fun route(destination: Destination, user: UserAccess) {
        routePremiumContent(destination.contentId, user.isPremium)
    }

    private fun routePremiumContent(contentId: String, isPremium: Boolean) {
        if (isPremium) {
            if (flags.premiumExperimentEnabled) {
                screenRouter.openPremiumExperiment(contentId)
            } else {
                screenRouter.showPaywall(contentId)
            }
        } else {
            screenRouter.showPaywall(contentId)
        }
    }
}

data class UserAccess(val isPremium: Boolean)

data class Destination(val contentId: String)

data class ExperimentFlags(val premiumExperimentEnabled: Boolean)

interface ScreenRouter {
    fun openPremiumContent(contentId: String)
    fun openPremiumExperiment(contentId: String)
    fun showPaywall(contentId: String)
}
