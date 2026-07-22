// swift-tools-version: 5.9

import PackageDescription

let package = Package(
    name: "AcmeApp",
    platforms: [.iOS(.v16)],
    products: [
        .library(name: "AcmeApp", targets: ["AcmeApp"])
    ],
    targets: [
        .target(name: "AcmeApp")
    ]
)
