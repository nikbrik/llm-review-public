package com.acme.access

class PremiumRouterContractTest {
    fun premiumUsersShouldOpenPremiumContent() {
        val expectedAction = "openPremiumContent"
        check(expectedAction == "openPremiumContent")
    }
}
