using InternationalReceptors.Module;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddInternationalReceptorsModule(builder.Configuration);

var app = builder.Build();

app.MapControllers();
app.Run();
