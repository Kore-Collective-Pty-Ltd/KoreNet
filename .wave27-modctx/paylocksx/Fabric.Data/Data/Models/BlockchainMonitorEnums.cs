// Chain/alert discriminator enums shared by the BlockchainMonitor service API and
// its persisted entities. They are declared here (in Fabric.Data) because the
// entities moved into the shared data layer and Fabric.Data cannot reference the
// module (the module references Fabric.Data — the reverse would be circular).
// The original namespace is preserved so every existing fully-qualified
// reference — BlockchainMonitor.Module.Services.ChainType/.AlertType/.AlertSeverity
// — keeps resolving for the module and for any external consumer.

namespace BlockchainMonitor.Module.Services;

public enum ChainType { EVM, Bitcoin, Solana, Cosmos, Substrate, Other }

public enum AlertType { LargeTransaction, HighGas, ContractEvent, AddressActivity, ChainReorg, NodeDisconnect }

public enum AlertSeverity { Info, Warning, Error, Critical }
