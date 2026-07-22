package com.acme.access

object PaywallCopy {
    fun title(isReturningUser: Boolean): String {
        return if (isReturningUser) {
            "Continue with Premium"
        } else {
            "Unlock Premium"
        }
    }
}
