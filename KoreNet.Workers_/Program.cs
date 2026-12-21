// korenet-workers: the satellite host for the settlement-boundary consumers
// that historically lived inside the monolithic KoreNet.API image.
// Phase 1 of the API modular split: background workers move out first —
// they already communicate exclusively through Service Bus subscriptions
// and the shared fabric store, so this host needs no HTTP surface at all.
using Common.Fabric;
using Microsoft.Extensions.Hosting;
using PaymentFinality.Module;
using PaymentFinality.Module.Workers;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddPaymentFinalityModule(builder.Configuration);

// Same durable subscription as the API-side registration: competing
// consumers on korenet-api-rtn-projection means each event is processed
// exactly once by whichever instance picks it up (idempotent projection
// makes concurrent drains safe), and the API copy can be retired later
// without a subscription migration.
builder.Services.AddHostedService<RtnAckProjectionConsumer>();


await builder.Build().RunAsync();
return 0;
