using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IDistinctionRenderer
    {
        Task<PrimevalDistinction> CreateDistinctionAsync(string category, string primary, string secondary, CancellationToken ct = default);
        Task<string> RenderDistinctionAsync(PrimevalDistinction distinction, string format, CancellationToken ct = default);
        Task<List<PrimevalDistinction>> GetDistinctionsForVolumeAsync(int volumeNumber, CancellationToken ct = default);
        Task<string> GenerateCinematicSceneAsync(PrimevalSceneDefinition scene, CancellationToken ct = default);
        Task<Dictionary<string, string>> GetVisualStylesAsync(CancellationToken ct = default);
    }

    public class DistinctionRenderer : IDistinctionRenderer
    {
        private readonly ILogger<DistinctionRenderer> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, PrimevalDistinction> _distinctions = new();

        private static readonly Dictionary<string, Dictionary<string, string>> VisualStyles = new()
        {
            ["CINEMATIC"] = new()
            {
                ["background"] = "#0a0a1a",
                ["primary_color"] = "#00d4ff",
                ["secondary_color"] = "#ff6b00",
                ["accent_color"] = "#00ff88",
                ["font_family"] = "Montserrat, sans-serif",
                ["header_style"] = "bold uppercase tracking-wide",
                ["animation"] = "fade-in-up"
            },
            ["SOVEREIGN"] = new()
            {
                ["background"] = "#1a0a2e",
                ["primary_color"] = "#ffd700",
                ["secondary_color"] = "#c0c0c0",
                ["accent_color"] = "#ff4444",
                ["font_family"] = "Playfair Display, serif",
                ["header_style"] = "elegant serif",
                ["animation"] = "royal-entrance"
            },
            ["QUANTUM"] = new()
            {
                ["background"] = "#000011",
                ["primary_color"] = "#00ffff",
                ["secondary_color"] = "#ff00ff",
                ["accent_color"] = "#ffff00",
                ["font_family"] = "Space Mono, monospace",
                ["header_style"] = "glitch effect",
                ["animation"] = "quantum-flicker"
            },
            ["REGULATORY"] = new()
            {
                ["background"] = "#ffffff",
                ["primary_color"] = "#003366",
                ["secondary_color"] = "#666666",
                ["accent_color"] = "#cc0000",
                ["font_family"] = "Times New Roman, serif",
                ["header_style"] = "formal document",
                ["animation"] = "none"
            },
            ["PRIMEVAL"] = new()
            {
                ["background"] = "#0d0d0d",
                ["primary_color"] = "#8b4513",
                ["secondary_color"] = "#daa520",
                ["accent_color"] = "#228b22",
                ["font_family"] = "Cinzel, serif",
                ["header_style"] = "ancient mystical",
                ["animation"] = "primeval-pulse"
            }
        };

        public DistinctionRenderer(
            ILogger<DistinctionRenderer> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalDistinction> CreateDistinctionAsync(
            string category,
            string primary,
            string secondary,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating distinction: {Category} - {Primary} vs {Secondary}",
                category, primary, secondary);

            var distinction = new PrimevalDistinction
            {
                DistinctionId = Guid.Empty.ToString("N").ToUpper(),
                Category = category,
                PrimaryElement = primary,
                SecondaryElement = secondary,
                Contrast = CalculateContrast(primary, secondary),
                RenderStyle = DetermineRenderStyle(category),
                VisualAttributes = GetVisualAttributesForCategory(category)
            };

            _distinctions[distinction.DistinctionId] = distinction;

            await _auditTrail.LogAsync("PrimevalDistinctionCreated", new
            {
                distinction.DistinctionId,
                distinction.Category,
                distinction.PrimaryElement,
                distinction.SecondaryElement,
                distinction.Contrast,
                distinction.RenderStyle
            });

            return distinction;
        }

        public async Task<string> RenderDistinctionAsync(
            PrimevalDistinction distinction,
            string format,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Rendering distinction {DistinctionId} in format {Format}",
                distinction.DistinctionId, format);

            var style = VisualStyles.GetValueOrDefault(distinction.RenderStyle, VisualStyles["CINEMATIC"]);

            var rendered = format.ToUpper() switch
            {
                "HTML" => RenderAsHtml(distinction, style),
                "SVG" => RenderAsSvg(distinction, style),
                "PDF_ELEMENT" => RenderAsPdfElement(distinction, style),
                "JSON" => RenderAsJson(distinction, style),
                _ => RenderAsText(distinction)
            };

            await _auditTrail.LogAsync("PrimevalDistinctionRendered", new
            {
                distinction.DistinctionId,
                format,
                outputLength = rendered.Length
            });

            return rendered;
        }

        public async Task<List<PrimevalDistinction>> GetDistinctionsForVolumeAsync(
            int volumeNumber,
            CancellationToken ct = default)
        {
            var volumeDistinctions = new List<PrimevalDistinction>();

            var categories = GetCategoriesForVolume(volumeNumber);
            foreach (var category in categories)
            {
                var elements = GetElementsForCategory(category);
                for (int i = 0; i < elements.Count - 1; i++)
                {
                    var distinction = await CreateDistinctionAsync(
                        category, elements[i], elements[i + 1], ct);
                    volumeDistinctions.Add(distinction);
                }
            }

            return volumeDistinctions;
        }

        public async Task<string> GenerateCinematicSceneAsync(
            PrimevalSceneDefinition scene,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating cinematic scene {SceneNumber}: {Title}",
                scene.SceneNumber, scene.Title);

            var style = VisualStyles.GetValueOrDefault(scene.VisualStyle, VisualStyles["CINEMATIC"]);

            var sceneHtml = $@"
<div class='primeval-scene' data-scene='{scene.SceneNumber}' style='background: {style["background"]}; color: {style["primary_color"]}; font-family: {style["font_family"]}; padding: 40px; margin: 20px 0; border-radius: 8px;'>
    <h2 style='color: {style["accent_color"]}; text-transform: uppercase; letter-spacing: 2px;'>Scene {scene.SceneNumber}</h2>
    <h3 style='color: {style["secondary_color"]}; margin-bottom: 20px;'>{scene.Title}</h3>
    <div class='scene-content' style='line-height: 1.8; font-size: 16px;'>
        {scene.Content}
    </div>
    <div class='related-steps' style='margin-top: 20px; padding-top: 20px; border-top: 1px solid {style["secondary_color"]}40;'>
        <span style='color: {style["secondary_color"]}; font-size: 12px;'>Related Steps: {string.Join(", ", scene.RelatedSteps)}</span>
    </div>
</div>";

            await _auditTrail.LogAsync("PrimevalCinematicSceneGenerated", new
            {
                scene.SceneNumber,
                scene.Title,
                scene.VisualStyle,
                relatedStepsCount = scene.RelatedSteps.Count
            });

            return sceneHtml;
        }

        public async Task<Dictionary<string, string>> GetVisualStylesAsync(CancellationToken ct = default)
        {
            var styles = new Dictionary<string, string>();
            foreach (var (styleName, styleProps) in VisualStyles)
            {
                styles[styleName] = System.Text.Json.JsonSerializer.Serialize(styleProps);
            }
            return styles;
        }

        private decimal CalculateContrast(string primary, string secondary)
        {
            var primaryHash = Math.Abs(primary.GetHashCode());
            var secondaryHash = Math.Abs(secondary.GetHashCode());
            var diff = Math.Abs(primaryHash - secondaryHash);
            return Math.Min(1.0m, (decimal)diff / int.MaxValue * 10);
        }

        private string DetermineRenderStyle(string category)
        {
            return category.ToUpper() switch
            {
                "COMPLIANCE" or "REGULATORY" => "REGULATORY",
                "QUANTUM" or "FIELD" => "QUANTUM",
                "SOVEREIGN" or "GOVERNANCE" => "SOVEREIGN",
                "PRIMEVAL" or "ANCIENT" => "PRIMEVAL",
                _ => "CINEMATIC"
            };
        }

        private Dictionary<string, string> GetVisualAttributesForCategory(string category)
        {
            var style = DetermineRenderStyle(category);
            return new Dictionary<string, string>(VisualStyles.GetValueOrDefault(style, VisualStyles["CINEMATIC"]));
        }

        private List<string> GetCategoriesForVolume(int volumeNumber)
        {
            var bookNumber = (volumeNumber - 1) / 12 + 1;
            return bookNumber switch
            {
                1 => new List<string> { "GENESIS", "CREATION", "FOUNDATION" },
                2 => new List<string> { "FIELD", "QUANTUM", "ENERGY" },
                3 => new List<string> { "DISTINCTION", "CONTRAST", "CLARITY" },
                4 => new List<string> { "IMPULSE", "MOMENTUM", "FORCE" },
                5 => new List<string> { "CONTINUITY", "HARMONY", "RESONANCE" },
                6 => new List<string> { "DIRECTION", "LATTICE", "STRUCTURE" },
                7 => new List<string> { "VALUE", "PRECURSOR", "POTENTIAL" },
                8 => new List<string> { "COMPLIANCE", "REGULATORY", "GOVERNANCE" },
                9 => new List<string> { "INTEGRATION", "SYNTHESIS", "UNITY" },
                10 => new List<string> { "VISIBILITY", "TRANSPARENCY", "CLARITY" },
                11 => new List<string> { "AUTHORITY", "SOVEREIGNTY", "POWER" },
                12 => new List<string> { "COMPLETION", "FULFILLMENT", "TRANSCENDENCE" },
                _ => new List<string> { "PRIMEVAL", "SOURCE", "ORIGIN" }
            };
        }

        private List<string> GetElementsForCategory(string category)
        {
            return category.ToUpper() switch
            {
                "GENESIS" => new List<string> { "Void", "Light", "Form", "Life" },
                "CREATION" => new List<string> { "Thought", "Word", "Action", "Manifestation" },
                "FOUNDATION" => new List<string> { "Earth", "Water", "Fire", "Air", "Ether" },
                "FIELD" => new List<string> { "Potential", "Kinetic", "Quantum", "Unified" },
                "QUANTUM" => new List<string> { "Superposition", "Entanglement", "Collapse", "Coherence" },
                "ENERGY" => new List<string> { "Source", "Flow", "Transform", "Release" },
                "DISTINCTION" => new List<string> { "Self", "Other", "Boundary", "Unity" },
                "CONTRAST" => new List<string> { "Light", "Shadow", "Balance", "Harmony" },
                "CLARITY" => new List<string> { "Fog", "Clearing", "Vision", "Insight" },
                "IMPULSE" => new List<string> { "Stillness", "Motion", "Acceleration", "Velocity" },
                "MOMENTUM" => new List<string> { "Inertia", "Force", "Direction", "Impact" },
                "FORCE" => new List<string> { "Attraction", "Repulsion", "Binding", "Liberation" },
                "CONTINUITY" => new List<string> { "Past", "Present", "Future", "Eternal" },
                "HARMONY" => new List<string> { "Discord", "Resolution", "Consonance", "Symphony" },
                "RESONANCE" => new List<string> { "Frequency", "Amplitude", "Phase", "Synchrony" },
                "DIRECTION" => new List<string> { "North", "South", "East", "West", "Center" },
                "LATTICE" => new List<string> { "Node", "Edge", "Face", "Volume" },
                "STRUCTURE" => new List<string> { "Foundation", "Framework", "Architecture", "Design" },
                "VALUE" => new List<string> { "Intrinsic", "Extrinsic", "Potential", "Realized" },
                "PRECURSOR" => new List<string> { "Seed", "Sprout", "Growth", "Fruit" },
                "POTENTIAL" => new List<string> { "Dormant", "Awakening", "Active", "Fulfilled" },
                "COMPLIANCE" => new List<string> { "Rule", "Adherence", "Verification", "Certification" },
                "REGULATORY" => new List<string> { "Standard", "Requirement", "Audit", "Approval" },
                "GOVERNANCE" => new List<string> { "Policy", "Process", "Control", "Oversight" },
                _ => new List<string> { "Alpha", "Beta", "Gamma", "Omega" }
            };
        }

        private string RenderAsHtml(PrimevalDistinction distinction, Dictionary<string, string> style)
        {
            return $@"
<div class='primeval-distinction' style='background: {style["background"]}; padding: 30px; border-radius: 8px; margin: 15px 0;'>
    <div style='display: flex; justify-content: space-between; align-items: center;'>
        <div style='flex: 1; text-align: center; color: {style["primary_color"]}; font-family: {style["font_family"]};'>
            <h3 style='margin: 0;'>{distinction.PrimaryElement}</h3>
        </div>
        <div style='width: 100px; text-align: center; color: {style["accent_color"]};'>
            <span style='font-size: 24px;'>&#x2194;</span>
            <div style='font-size: 12px;'>Contrast: {distinction.Contrast:P0}</div>
        </div>
        <div style='flex: 1; text-align: center; color: {style["secondary_color"]}; font-family: {style["font_family"]};'>
            <h3 style='margin: 0;'>{distinction.SecondaryElement}</h3>
        </div>
    </div>
    <div style='text-align: center; margin-top: 15px; color: {style["accent_color"]}; font-size: 14px;'>
        Category: {distinction.Category}
    </div>
</div>";
        }

        private string RenderAsSvg(PrimevalDistinction distinction, Dictionary<string, string> style)
        {
            return $@"
<svg width='400' height='150' xmlns='http://www.w3.org/2000/svg'>
    <rect width='100%' height='100%' fill='{style["background"]}'/>
    <text x='100' y='75' fill='{style["primary_color"]}' font-family='{style["font_family"]}' font-size='18' text-anchor='middle'>{distinction.PrimaryElement}</text>
    <line x1='150' y1='75' x2='250' y2='75' stroke='{style["accent_color"]}' stroke-width='2'/>
    <text x='200' y='95' fill='{style["accent_color"]}' font-size='10' text-anchor='middle'>{distinction.Contrast:P0}</text>
    <text x='300' y='75' fill='{style["secondary_color"]}' font-family='{style["font_family"]}' font-size='18' text-anchor='middle'>{distinction.SecondaryElement}</text>
    <text x='200' y='130' fill='{style["accent_color"]}' font-size='12' text-anchor='middle'>{distinction.Category}</text>
</svg>";
        }

        private string RenderAsPdfElement(PrimevalDistinction distinction, Dictionary<string, string> style)
        {
            return System.Text.Json.JsonSerializer.Serialize(new
            {
                type = "distinction",
                id = distinction.DistinctionId,
                primary = distinction.PrimaryElement,
                secondary = distinction.SecondaryElement,
                category = distinction.Category,
                contrast = distinction.Contrast,
                style = style
            });
        }

        private string RenderAsJson(PrimevalDistinction distinction, Dictionary<string, string> style)
        {
            return System.Text.Json.JsonSerializer.Serialize(new
            {
                distinction,
                style,
                renderedAt = DateTime.UtcNow
            }, new System.Text.Json.JsonSerializerOptions { WriteIndented = true });
        }

        private string RenderAsText(PrimevalDistinction distinction)
        {
            return $"[{distinction.Category}] {distinction.PrimaryElement} <--({distinction.Contrast:P0})--> {distinction.SecondaryElement}";
        }
    }
}
