using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using KoreValues.Core.Models;

namespace KoreValues.Core.Interfaces
{
    public interface IKoreValueService
    {
        Task<KoreValueDto> CreateAsync(KoreValueDto dto);
        Task<KoreValueDto?> GetByIdAsync(Guid id);
        Task<IEnumerable<KoreValueDto>> GetAllAsync();
    }
}
