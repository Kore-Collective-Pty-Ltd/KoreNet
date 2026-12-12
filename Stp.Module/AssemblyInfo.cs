using System.Runtime.CompilerServices;

// The standalone STP host composes the module and must mutate internal-set
// transfer fields (State/SelectedRail/SelectedProvider/ExternalReference)
// when hydrating records from durable storage.
[assembly: InternalsVisibleTo("Stp.Engine")]
