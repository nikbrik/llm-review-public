package com.acme.access

class TrialBannerFormatter {
    fun label(user: UserAccess): String {
        return if (user.isPremium) {
            "Premium active"
        } else {
            "Start premium trial"
        }
    }
}
