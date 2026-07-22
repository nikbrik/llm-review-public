package com.acme.develop

object DevelopRiskPolicy {
    fun shouldLogPremiumRouting(routeName: String): Boolean {
        return routeName.isNotBlank()
    }
}
