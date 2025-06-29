using System;
using System.Threading.Tasks;
using Grpc.Core;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreValues.Module.Services
{
    public class ValuesService : FabricData.FabricDataBase
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public ValuesService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public override async Task<SetValueResponse> SetValue(SetValueRequest request, ServerCallContext context)
        {
            try
            {
                var encryptedValue = await _encryption.EncryptAsync(request.Value);
                
                await _auditTrail.LogAsync("ValueSet", new 
                { 
                    key = request.Key,
                    owner = request.Owner,
                    requestedBy = context.Peer
                });

                return new SetValueResponse { Success = true };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SetValueError", new { error = ex.Message });
                return new SetValueResponse { Success = false };
            }
        }

        public override async Task<GetValueResponse> GetValue(GetValueRequest request, ServerCallContext context)
        {
            try
            {
                await _auditTrail.LogAsync("ValueAccessed", new 
                { 
                    key = request.Key,
                    owner = request.Owner,
                    requestedBy = context.Peer
                });

                return new GetValueResponse
                {
                    Found = true,
                    Value = "sample_value"
                };
            }
            catch (Exception ex)
            {
                return new GetValueResponse { Found = false };
            }
        }
    }
}
