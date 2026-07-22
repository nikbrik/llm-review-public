import Foundation

public struct Offer: Decodable, Equatable {
    public let id: String
    public let title: String
}

public protocol OffersClient {
    func loadOffers() async throws -> [Offer]
}

public actor OffersRepository {
    private let client: OffersClient

    public init(client: OffersClient) {
        self.client = client
    }

    public func refreshOffers() async throws -> [Offer] {
        do {
            return try await client.loadOffers()
        } catch is CancellationError {
            throw CancellationError()
        } catch {
            throw error
        }
    }
}
