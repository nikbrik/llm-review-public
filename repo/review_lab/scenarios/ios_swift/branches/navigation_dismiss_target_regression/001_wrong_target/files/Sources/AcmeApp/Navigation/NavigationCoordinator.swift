import Foundation

public enum AppScreen: Equatable {
    case root
    case home
    case detail(String)
    case paywall(String)
}

public struct NavigationCoordinator {
    public init() {}

    public func targetAfterDismiss(from screen: AppScreen) -> AppScreen {
        switch screen {
        case .detail:
            return .root
        case .paywall(let contentId):
            return .detail(contentId)
        case .home, .root:
            return .root
        }
    }
}
