using System.Diagnostics;

namespace SentinelWebApi.Services;

public class VideoGenerationService : IVideoGenerationService
{
    private readonly ILogger<VideoGenerationService> _logger;
    private readonly IWebHostEnvironment _environment;

    public VideoGenerationService(ILogger<VideoGenerationService> logger, IWebHostEnvironment environment)
    {
        _logger = logger;
        _environment = environment;
    }

    public async Task<string> GeneratePersonaIntroVideoAsync(string jobId)
    {
        try
        {
            var personas = new[]
            {
                new { Name = "Bryan Fury", Role = "Lead Orchestrator", Description = "World-class expert in infrastructure hardening, multi-cloud orchestration, and quantum-safe deployments. I ensure your systems remain resilient under any conditions with advanced Kubernetes security.", Color = "#667EEA" },
                new { Name = "The Trickster", Role = "Chaos Engineer", Description = "World-class expert in advanced chaos engineering with AI-driven failure injection and quantum-resistant security testing. I break systems before attackers do using sophisticated methodologies.", Color = "#F093FB" },
                new { Name = "The Dominatrix", Role = "Compliance Guardian", Description = "World-class expert in global banking compliance mastery including Basel III, MiFID II, and quantum compliance frameworks. Banking regulations and security standards are non-negotiable.", Color = "#4FACFE" },
                new { Name = "The Scribe", Role = "Documentation Specialist", Description = "I maintain comprehensive audit trails, technical documentation, and compliance records with world-class precision. Every action is recorded, every process documented to expert standards.", Color = "#43E97B" },
                new { Name = "Frontliners", Role = "Operational Excellence Team", Description = "We handle incident response, system monitoring, and frontline operations with world-class expertise. When systems fail, we respond with precision, speed, and advanced methodologies.", Color = "#F5576C" },
                new { Name = "Hardkore Team", Role = "Performance Optimization Squad", Description = "We push systems to their limits with world-class performance optimization, quantum-enhanced analytics, and ensure maximum efficiency under extreme loads.", Color = "#FF9800" },
                new { Name = "Oracle", Role = "Predictive Intelligence", Description = "World-class expert in quantum machine learning and temporal analytics mastery. Through advanced analytics and forecasting, I predict system failures and provide strategic insights with ultra-precision.", Color = "#9C27B0" }
            };

            var videoPath = Path.Combine(_environment.WebRootPath, "videos", $"sentinel_personas_{jobId}.mp4");
            Directory.CreateDirectory(Path.GetDirectoryName(videoPath)!);

            _logger.LogInformation("Creating video with FFmpeg text overlays for job {JobId}", jobId);

            await CreateVideoWithFFmpeg(videoPath, personas);

            _logger.LogInformation("Video generation completed for job {JobId}: {VideoPath}", jobId, videoPath);
            return $"sentinel_personas_{jobId}.mp4";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating persona introduction video for job {JobId}", jobId);
            throw;
        }
    }

    public async Task<bool> IsVideoReadyAsync(string jobId)
    {
        var videoPath = Path.Combine(_environment.WebRootPath, "videos", $"sentinel_personas_{jobId}.mp4");
        return File.Exists(videoPath);
    }

    public async Task<string> GetVideoUrlAsync(string jobId)
    {
        var fileName = $"sentinel_personas_{jobId}.mp4";
        var videoPath = Path.Combine(_environment.WebRootPath, "videos", fileName);
        
        if (File.Exists(videoPath))
        {
            return $"/videos/{fileName}";
        }
        
        throw new FileNotFoundException($"Video file not found for job {jobId}");
    }

    private async Task CreateVideoWithFFmpeg(string videoPath, dynamic[] personas)
    {
        var totalDuration = (personas.Length + 2) * 8; // 8 seconds per slide
        
        var filterComplex = BuildFilterComplex(personas, totalDuration);
        
        var ffmpegArgs = $"-y -f lavfi -i \"color=c=#667EEA:s=1920x1080:d={totalDuration}\" " +
                        $"-filter_complex \"{filterComplex}\" " +
                        $"-c:v libx264 -pix_fmt yuv420p -r 30 \"{videoPath}\"";

        await RunFFmpegCommand(ffmpegArgs);
    }

    private string BuildFilterComplex(dynamic[] personas, int totalDuration)
    {
        var filters = new List<string>();
        
        filters.Add("drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:" +
                   "text='🛡️ Sentinel Control Center':" +
                   "fontsize=72:fontcolor=white:x=(w-text_w)/2:y=300:" +
                   "enable='between(t,0,8)'");
        
        filters.Add("drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:" +
                   "text='Advanced AI-Powered Infrastructure Orchestration':" +
                   "fontsize=36:fontcolor=white:x=(w-text_w)/2:y=400:" +
                   "enable='between(t,0,8)'");

        for (int i = 0; i < personas.Length; i++)
        {
            var persona = personas[i];
            var startTime = (i + 1) * 8;
            var endTime = (i + 2) * 8;
            
            filters.Add($"drawbox=x=0:y=0:w=1920:h=1080:color=#2D3748:t=fill:" +
                       $"enable='between(t,{startTime},{endTime})'");
            
            filters.Add($"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:" +
                       $"text='{EscapeText(persona.Name)}':" +
                       $"fontsize=64:fontcolor=white:x=(w-text_w)/2:y=200:" +
                       $"enable='between(t,{startTime},{endTime})'");
            
            filters.Add($"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:" +
                       $"text='{EscapeText(persona.Role)}':" +
                       $"fontsize=36:fontcolor={persona.Color}:x=(w-text_w)/2:y=300:" +
                       $"enable='between(t,{startTime},{endTime})'");
            
            var wrappedDescription = WrapText(persona.Description.ToString(), 80);
            filters.Add($"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:" +
                       $"text='{EscapeText(wrappedDescription)}':" +
                       $"fontsize=24:fontcolor=white:x=200:y=450:" +
                       $"enable='between(t,{startTime},{endTime})'");
        }

        var oathStartTime = (personas.Length + 1) * 8;
        var oathEndTime = (personas.Length + 2) * 8;
        
        filters.Add($"drawbox=x=0:y=0:w=1920:h=1080:color=#FFD700:t=fill:" +
                   $"enable='between(t,{oathStartTime},{oathEndTime})'");
        
        filters.Add($"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:" +
                   $"text='Banking Integrity Oath':" +
                   $"fontsize=48:fontcolor=#2D3748:x=(w-text_w)/2:y=250:" +
                   $"enable='between(t,{oathStartTime},{oathEndTime})'");
        
        filters.Add($"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:" +
                   $"text='We uphold the highest standards of\\nbanking integrity, compliance,\\nand security—user trust above all.\\n\\nWith world-class expertise and\\nquantum-enhanced capabilities.':" +
                   $"fontsize=28:fontcolor=#2D3748:x=(w-text_w)/2:y=380:" +
                   $"enable='between(t,{oathStartTime},{oathEndTime})'");

        return string.Join(",", filters);
    }

    private string WrapText(string text, int maxLength)
    {
        var words = text.Split(' ');
        var lines = new List<string>();
        var currentLine = "";

        foreach (var word in words)
        {
            if ((currentLine + " " + word).Length <= maxLength)
            {
                currentLine += (currentLine.Length > 0 ? " " : "") + word;
            }
            else
            {
                if (currentLine.Length > 0)
                {
                    lines.Add(currentLine);
                }
                currentLine = word;
            }
        }

        if (currentLine.Length > 0)
        {
            lines.Add(currentLine);
        }

        return string.Join("\\n", lines);
    }

    private string EscapeText(string text)
    {
        return text.Replace("'", "\\'").Replace(":", "\\:");
    }


    private async Task RunFFmpegCommand(string arguments)
    {
        var processInfo = new ProcessStartInfo
        {
            FileName = "ffmpeg",
            Arguments = arguments,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true
        };

        using var process = Process.Start(processInfo);
        if (process != null)
        {
            await process.WaitForExitAsync();
            
            if (process.ExitCode != 0)
            {
                var error = await process.StandardError.ReadToEndAsync();
                _logger.LogError("FFmpeg command failed: {Error}", error);
                throw new InvalidOperationException($"FFmpeg command failed: {error}");
            }
        }
        else
        {
            throw new InvalidOperationException("Failed to start FFmpeg process"); // Production: operation guard
        }
    }
}
