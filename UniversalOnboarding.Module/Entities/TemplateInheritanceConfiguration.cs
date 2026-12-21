using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

public sealed class TemplateInheritanceConfiguration : IEntityTypeConfiguration<TemplateEntity>
{
    public void Configure(EntityTypeBuilder<TemplateEntity> entity)
    {
        entity.HasOne<TemplateEntity>().WithMany()
            .HasForeignKey(template => template.ParentTemplateKey)
            .HasPrincipalKey(template => template.TemplateKey)
            .OnDelete(DeleteBehavior.Restrict)
            .HasConstraintName("FK_templates_parent");
    }
}
