using System.Text;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Dependency-free PDF 1.4 writer — text documents only (Helvetica, letter
/// page, line wrap). Output is DETERMINISTIC: no timestamps, no random IDs —
/// the trailer /ID is derived from the caller-supplied document hash, so the
/// same input always produces byte-identical bytes.
/// </summary>
public static class PdfWriter
{
    private const double PageWidth = 612;   // US Letter
    private const double PageHeight = 792;
    private const double Margin = 50;
    private const double TitleSize = 16;
    private const double BodySize = 9.5;
    private const double Leading = 13;
    private const int MaxCharsPerLine = 105;

    /// <summary>
    /// Render a text document to PDF bytes.
    /// </summary>
    /// <param name="title">Document title (metadata + page-1 heading).</param>
    /// <param name="lines">Body lines (wrapped at ~105 chars).</param>
    /// <param name="documentId">Stable hex id used for the trailer /ID — pass
    /// the document's SHA-256 hash for content-addressed determinism.</param>
    public static byte[] Write(string title, IReadOnlyList<string> lines, string documentId)
    {
        // Wrap lines; blank input still yields one empty line.
        var wrapped = new List<string>();
        foreach (var line in lines.Count == 0 ? new[] { "" } : lines)
        {
            var s = line ?? string.Empty;
            while (s.Length > MaxCharsPerLine)
            {
                var cut = s.LastIndexOf(' ', MaxCharsPerLine);
                if (cut < 20) cut = MaxCharsPerLine;
                wrapped.Add(s[..cut]);
                s = s[cut..].TrimStart();
            }
            wrapped.Add(s);
        }

        var linesPerPage = (int)Math.Floor((PageHeight - Margin * 2 - Leading * 2) / Leading);
        var pages = new List<List<string>>();
        for (var i = 0; i < wrapped.Count; i += linesPerPage)
            pages.Add(wrapped.Skip(i).Take(linesPerPage).ToList());
        if (pages.Count == 0) pages.Add(new List<string>());

        // ---- object numbering: 1 catalog, 2 pages, 3 reg font, 4 bold font,
        // then per page: page obj + content obj, last obj = info.
        var pageObjIds = new List<int>();
        var contentObjIds = new List<int>();
        var nextId = 5;
        for (var p = 0; p < pages.Count; p++)
        {
            pageObjIds.Add(nextId++);
            contentObjIds.Add(nextId++);
        }
        var infoId = nextId;

        var objects = new Dictionary<int, byte[]>();
        objects[1] = Obj("<< /Type /Catalog /Pages 2 0 R >>");
        objects[2] = Obj($"<< /Type /Pages /Kids [{string.Join(" ", pageObjIds.Select(id => $"{id} 0 R"))}] /Count {pages.Count} >>");
        objects[3] = Obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>");
        objects[4] = Obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");

        for (var p = 0; p < pages.Count; p++)
        {
            objects[pageObjIds[p]] = Obj(
                $"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PageWidth} {PageHeight}] " +
                $"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {contentObjIds[p]} 0 R >>");

            var sb = new StringBuilder();
            var y = PageHeight - Margin;
            if (p == 0)
            {
                sb.Append($"BT /F2 {TitleSize} Tf {Margin} {y} Td ({Esc(title)}) Tj ET\n");
                y -= Leading * 2;
                // rule under the title
                sb.Append($"{Margin} {y + 6} m {PageWidth - Margin} {y + 6} l S\n");
            }
            sb.Append($"BT /F1 {BodySize} Tf {Leading} TL {Margin} {y} Td\n");
            foreach (var line in pages[p])
                sb.Append($"({Esc(line)}) Tj T*\n");
            sb.Append("ET\n");
            sb.Append($"BT /F1 8 Tf {PageWidth / 2 - 20} {Margin / 2} Td (Page {p + 1} of {pages.Count}) Tj ET\n");

            objects[contentObjIds[p]] = Stream(sb.ToString());
        }

        objects[infoId] = Obj(
            $"<< /Title ({Esc(title)}) /Author (Universal Onboarding Factory) " +
            $"/Producer (UniversalOnboarding.Module PdfWriter) >>");

        // ---- assemble with xref ----
        using var ms = new MemoryStream();
        var header = Encoding.ASCII.GetBytes("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n");
        ms.Write(header);
        var offsets = new int[nextId + 1];
        for (var id = 1; id <= infoId; id++)
        {
            offsets[id] = (int)ms.Position;
            var head = Encoding.ASCII.GetBytes($"{id} 0 obj\n");
            ms.Write(head);
            ms.Write(objects[id]);
            ms.Write(Encoding.ASCII.GetBytes("\nendobj\n"));
        }

        var xrefAt = (int)ms.Position;
        var xref = new StringBuilder($"xref\n0 {nextId + 1}\n0000000000 65535 f \n");
        for (var id = 1; id <= infoId; id++)
            xref.Append($"{offsets[id]:D10} 00000 n \n");
        ms.Write(Encoding.ASCII.GetBytes(xref.ToString()));

        var idHex = NormalizeId(documentId);
        ms.Write(Encoding.ASCII.GetBytes(
            $"trailer\n<< /Size {nextId + 1} /Root 1 0 R /Info {infoId} 0 R " +
            $"/ID [<{idHex}> <{idHex}>] >>\nstartxref\n{xrefAt}\n%%EOF\n"));

        return ms.ToArray();
    }

    /// <summary>Word-wrap free JSON flattening: renders a JsonNode into readable PDF lines.</summary>
    public static IReadOnlyList<string> JsonToLines(string json, int indentWidth = 2)
    {
        var lines = new List<string>();
        try
        {
            var node = System.Text.Json.Nodes.JsonNode.Parse(json);
            var options = new System.Text.Json.JsonSerializerOptions { WriteIndented = true, IndentSize = indentWidth };
            lines.AddRange(node!.ToJsonString(options).Split('\n').Select(l => l.TrimEnd('\r')));
        }
        catch (System.Text.Json.JsonException)
        {
            lines.AddRange(json.Split('\n').Select(l => l.TrimEnd('\r')));
        }
        return lines;
    }

    private static byte[] Obj(string body) => Encoding.ASCII.GetBytes(body);

    private static byte[] Stream(string content)
    {
        var bytes = Encoding.Latin1.GetBytes(content);
        var head = Encoding.ASCII.GetBytes($"<< /Length {bytes.Length} >>\nstream\n");
        var tail = Encoding.ASCII.GetBytes("endstream");
        var all = new byte[head.Length + bytes.Length + tail.Length];
        Buffer.BlockCopy(head, 0, all, 0, head.Length);
        Buffer.BlockCopy(bytes, 0, all, head.Length, bytes.Length);
        Buffer.BlockCopy(tail, 0, all, head.Length + bytes.Length, tail.Length);
        return all;
    }

    /// <summary>PDF string escape + Latin-1 fold (deterministic — no UTF-8 in content streams).</summary>
    private static string Esc(string s)
    {
        var sb = new StringBuilder(s.Length);
        foreach (var c in s)
        {
            sb.Append(c switch
            {
                '(' => "\\(", ')' => "\\)", '\\' => "\\\\",
                >= ' ' and <= '~' or >= '\u00A0' and <= 'ÿ' => c.ToString(),
                _ => "?"
            });
        }
        return sb.ToString();
    }

    private static string NormalizeId(string documentId)
    {
        var hex = new string(documentId.Where(Uri.IsHexDigit).ToArray()).ToLowerInvariant();
        return hex.Length >= 32 ? hex[..32] : hex.PadRight(32, '0');
    }
}
