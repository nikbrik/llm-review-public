import Foundation

public protocol ScreenRouting {
    func openPremiumContent(_ contentId: String)
    func showPaywall(_ contentId: String)
    func openPreview(_ contentId: String)
}

public struct UserAccess {
    public let isPremium: Bool
    public let canUseNewPremiumRoute: Bool

    public init(isPremium: Bool, canUseNewPremiumRoute: Bool = false) {
        self.isPremium = isPremium
        self.canUseNewPremiumRoute = canUseNewPremiumRoute
    }
}

public final class PremiumRouter {
    private let screenRouter: ScreenRouting

    public init(screenRouter: ScreenRouting) {
        self.screenRouter = screenRouter
    }

    public func route(contentId: String, user: UserAccess) {
        if user.isPremium {
            openPremium(contentId)
        } else {
            screenRouter.showPaywall(contentId)
        }
    }

    public func routeWithExperiment(contentId: String, user: UserAccess) {
        if user.canUseNewPremiumRoute {
            screenRouter.openPreview(contentId)
        } else if user.isPremium {
            screenRouter.showPaywall(contentId)
        } else {
            route(contentId: contentId, user: user)
        }
    }

    private func openPremium(_ contentId: String) {
        screenRouter.openPremiumContent(contentId)
    }
}
