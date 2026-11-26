import re

SRC = r"C:/Code/KoreNetFinal/KoreNet/KoreNet.Sovereign.Core/Data/SovereignDbContext.cs"
OUT = r"C:/Code/KoreNetFinal/KoreNet/Fabric.Data/Data/Configuration/SovereignConfigurations.cs"

src = open(SRC, encoding="utf-8").read()
lines = src.split("\n")

extras = {}
for m in re.finditer(r'modelBuilder\.Entity<(\w+)>\(\)\s*(.*?);', src):
    ent, body = m.group(1), m.group(2).strip()
    extras.setdefault(ent, []).append(body + ";")

method_re = re.compile(r'private static void (Configure\w+)\(ModelBuilder modelBuilder\)')
entity_re = re.compile(r'\s*modelBuilder\.Entity<(\w+)>\(entity =>')

methods = []
cur_name = None
cur_entities = None
i = 0
n = len(lines)
while i < n:
    line = lines[i]
    mm = method_re.search(line)
    if mm:
        cur_name = mm.group(1)
        cur_entities = []
        methods.append((cur_name, cur_entities))
        i += 1
        continue
    if cur_name in ("ConfigureSoftDeleteFilters", "ConfigureAdditionalIndexes"):
        i += 1
        continue
    em = entity_re.match(line)
    if em and cur_entities is not None:
        ent = em.group(1)
        # advance to the line containing the opening brace of the lambda body
        i += 1
        while i < n and "{" not in lines[i]:
            i += 1
        depth = lines[i].count("{") - lines[i].count("}")
        i += 1
        body = []
        while i < n and depth > 0:
            l = lines[i]
            depth += l.count("{") - l.count("}")
            if depth > 0:
                body.append(l)
            i += 1
        cur_entities.append((ent, body))
        continue
    i += 1

def class_name(method):
    return method.replace("Configure", "", 1) + "SchemaConfiguration"

out = []
out.append("using Fabric.Data.Data.Models.Sovereign;")
out.append("using Microsoft.EntityFrameworkCore;")
out.append("using Microsoft.EntityFrameworkCore.Metadata.Builders;")
out.append("")
out.append("namespace Fabric.Data.Data.Configuration;")
out.append("")
out.append("/// <summary>")
out.append("/// Sovereign module schema — migrated from KoreNet.Sovereign.Core's private")
out.append("/// SovereignDbContext.OnModelCreating into the shared Fabric store.")
out.append("/// All tables live in the \"sovereign\" schema; soft-delete query filters and")
out.append("/// index set are preserved 1:1 from the original Npgsql model.")
out.append("/// </summary>")

for method, ents in methods:
    if method in ("ConfigureSoftDeleteFilters", "ConfigureAdditionalIndexes"):
        continue
    if not ents:
        continue
    cname = class_name(method)
    if cname == "SchemaConfiguration":
        cname = "SovereignRootSchemaConfiguration"
    ifaces = ", ".join(f"IEntityTypeConfiguration<{e}>" for e, _ in ents)
    out.append(f"public sealed class {cname} : {ifaces}")
    out.append("{")
    for ent, body in ents:
        out.append(f"    public void Configure(EntityTypeBuilder<{ent}> entity)")
        out.append("    {")
        for x in extras.get(ent, []):
            frag = x.rstrip(";").strip()
            out.append("        entity" + frag + ";")
        for l in body:
            l2 = re.sub(r'entity\.ToTable\("([^"]+)"\)', r'entity.ToTable("\1", "sovereign")', l)
            out.append(l2.rstrip())
        out.append("    }")
        out.append("")
    out.append("}")
    out.append("")

open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(out))
print(f"wrote {len(out)} lines")
