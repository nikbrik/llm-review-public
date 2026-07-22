package com.acme.navigation

enum class Screen {
    ROOT,
    HOME,
    DETAIL
}

enum class Event {
    OPEN_DETAIL,
    BACK
}

class NavigationReducer {
    fun reduce(current: Screen, event: Event): Screen {
        return when (current to event) {
            Screen.HOME to Event.OPEN_DETAIL -> Screen.DETAIL
            Screen.DETAIL to Event.BACK -> Screen.HOME
            else -> current
        }
    }
}
