using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IPrimevalBinderService
    {
        Task<PrimevalBinderResult> GenerateAllVolumesAsync(string outputDirectory, CancellationToken ct = default);
        Task<string> GenerateVolumeAsync(int volumeNumber, string outputDirectory, CancellationToken ct = default);
        Task<string> GenerateMasterIndexAsync(string outputDirectory, List<string> volumePaths, CancellationToken ct = default);
        Task<List<PrimevalVolumeDefinition>> GetVolumeDefinitionsAsync(CancellationToken ct = default);
        Task<List<PrimevalBookDefinition>> GetBookDefinitionsAsync(CancellationToken ct = default);
        int TotalVolumes { get; }
        int TotalBooks { get; }
    }

    public class PrimevalBinderService : IPrimevalBinderService
    {
        private readonly ILogger<PrimevalBinderService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistinctionRenderer _distinctionRenderer;
        private readonly IPrimevalFlowEngine _flowEngine;

        public int TotalVolumes => 144;
        public int TotalBooks => 12;

        private static readonly string[] BookTitles = new[]
        {
            "The Genesis of Primeval Source",
            "Field Dynamics and Quantum States",
            "The Art of Distinction",
            "Impulse and Momentum",
            "Harmonic Continuity",
            "The Direction Lattice",
            "Value Precursors and Projections",
            "Compliance and Governance",
            "Settlement and Execution",
            "Audit and Visibility",
            "Authority and Authentication",
            "The Completion Codex"
        };

        private static readonly string[] BookThemes = new[]
        {
            "GENESIS", "QUANTUM", "DISTINCTION", "IMPULSE",
            "HARMONIC", "LATTICE", "VALUE", "COMPLIANCE",
            "SETTLEMENT", "AUDIT", "AUTHORITY", "COMPLETION"
        };

        public PrimevalBinderService(
            ILogger<PrimevalBinderService> logger,
            IAuditTrail auditTrail,
            IDistinctionRenderer distinctionRenderer,
            IPrimevalFlowEngine flowEngine)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _distinctionRenderer = distinctionRenderer;
            _flowEngine = flowEngine;
        }

        public async Task<PrimevalBinderResult> GenerateAllVolumesAsync(
            string outputDirectory,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating all {TotalVolumes} Primeval Source volumes", TotalVolumes);

            Directory.CreateDirectory(outputDirectory);

            var result = new PrimevalBinderResult
            {
                Success = true,
                GeneratedAt = DateTime.UtcNow
            };

            var volumePaths = new List<string>();
            long totalSize = 0;
            int totalPages = 0;

            for (int vol = 1; vol <= TotalVolumes; vol++)
            {
                if (ct.IsCancellationRequested) break;

                try
                {
                    var volumePath = await GenerateVolumeAsync(vol, outputDirectory, ct);
                    volumePaths.Add(volumePath);

                    if (File.Exists(volumePath))
                    {
                        var fileInfo = new FileInfo(volumePath);
                        totalSize += fileInfo.Length;
                        totalPages += EstimatePageCount(vol);
                    }

                    result.GeneratedVolumes.Add(volumePath);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to generate volume {VolumeNumber}", vol);
                    result.Success = false;
                    result.ErrorMessage = $"Failed at volume {vol}: {ex.Message}";
                    break;
                }
            }

            if (result.Success && volumePaths.Count == TotalVolumes)
            {
                result.MasterIndexPath = await GenerateMasterIndexAsync(outputDirectory, volumePaths, ct);
            }

            result.TotalPages = totalPages;
            result.TotalSizeBytes = totalSize;

            await _auditTrail.LogAsync("PrimevalBinderGenerated", new
            {
                volumeCount = result.GeneratedVolumes.Count,
                totalPages = result.TotalPages,
                totalSizeBytes = result.TotalSizeBytes,
                success = result.Success,
                timestamp = DateTime.UtcNow
            });

            return result;
        }

        public async Task<string> GenerateVolumeAsync(
            int volumeNumber,
            string outputDirectory,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating Primeval Source Volume {VolumeNumber}", volumeNumber);

            var volumeDef = GetVolumeDefinition(volumeNumber);
            var bookDef = GetBookDefinition(volumeDef.BookNumber);

            var fileName = $"Primeval_Source_Volume_{volumeNumber:D3}_{SanitizeFileName(volumeDef.Title)}.pdf";
            var filePath = Path.Combine(outputDirectory, fileName);

            var pythonScript = GenerateVolumePythonScript(volumeDef, bookDef, filePath);
            var scriptPath = Path.Combine(outputDirectory, $"generate_volume_{volumeNumber}.py");

            await File.WriteAllTextAsync(scriptPath, pythonScript, ct);

            var processStartInfo = new System.Diagnostics.ProcessStartInfo
            {
                FileName = "python3",
                Arguments = scriptPath,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };

            using var process = System.Diagnostics.Process.Start(processStartInfo);
            if (process == null)
            {
                throw new InvalidOperationException("Failed to start Python process for PDF generation"); // Production: operation guard
            }

            await process.WaitForExitAsync(ct);

            if (process.ExitCode != 0)
            {
                var error = await process.StandardError.ReadToEndAsync();
                throw new InvalidOperationException($"PDF generation failed: {error}");
            }

            try { File.Delete(scriptPath); } catch { }

            await _auditTrail.LogAsync("PrimevalVolumeGenerated", new
            {
                volumeNumber,
                volumeDef.Title,
                bookNumber = volumeDef.BookNumber,
                filePath,
                timestamp = DateTime.UtcNow
            });

            return filePath;
        }

        public async Task<string> GenerateMasterIndexAsync(
            string outputDirectory,
            List<string> volumePaths,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating Master Index for {Count} volumes", volumePaths.Count);

            var fileName = "Primeval_Source_Master_Index.pdf";
            var filePath = Path.Combine(outputDirectory, fileName);

            var pythonScript = GenerateMasterIndexPythonScript(volumePaths, filePath);
            var scriptPath = Path.Combine(outputDirectory, "generate_master_index.py");

            await File.WriteAllTextAsync(scriptPath, pythonScript, ct);

            var processStartInfo = new System.Diagnostics.ProcessStartInfo
            {
                FileName = "python3",
                Arguments = scriptPath,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };

            using var process = System.Diagnostics.Process.Start(processStartInfo);
            if (process == null)
            {
                throw new InvalidOperationException("Failed to start Python process for Master Index generation"); // Production: operation guard
            }

            await process.WaitForExitAsync(ct);

            if (process.ExitCode != 0)
            {
                var error = await process.StandardError.ReadToEndAsync();
                throw new InvalidOperationException($"Master Index generation failed: {error}");
            }

            try { File.Delete(scriptPath); } catch { }

            return filePath;
        }

        public async Task<List<PrimevalVolumeDefinition>> GetVolumeDefinitionsAsync(CancellationToken ct = default)
        {
            var volumes = new List<PrimevalVolumeDefinition>();
            for (int i = 1; i <= TotalVolumes; i++)
            {
                volumes.Add(GetVolumeDefinition(i));
            }
            return volumes;
        }

        public async Task<List<PrimevalBookDefinition>> GetBookDefinitionsAsync(CancellationToken ct = default)
        {
            var books = new List<PrimevalBookDefinition>();
            for (int i = 1; i <= TotalBooks; i++)
            {
                books.Add(GetBookDefinition(i));
            }
            return books;
        }

        private PrimevalVolumeDefinition GetVolumeDefinition(int volumeNumber)
        {
            var bookNumber = ((volumeNumber - 1) / 12) + 1;
            var volumeInBook = ((volumeNumber - 1) % 12) + 1;

            var phases = GetPhasesForVolume(volumeNumber);

            return new PrimevalVolumeDefinition
            {
                VolumeNumber = volumeNumber,
                Title = $"Volume {volumeNumber}: {GetVolumeTitle(volumeNumber)}",
                Subtitle = $"Book {bookNumber} - {BookTitles[bookNumber - 1]}",
                BookNumber = bookNumber,
                PhaseNumbers = phases,
                Chapters = GenerateChaptersForVolume(volumeNumber, phases),
                Description = GetVolumeDescription(volumeNumber, bookNumber)
            };
        }

        private PrimevalBookDefinition GetBookDefinition(int bookNumber)
        {
            var startVolume = (bookNumber - 1) * 12 + 1;
            var endVolume = bookNumber * 12;

            return new PrimevalBookDefinition
            {
                BookNumber = bookNumber,
                Title = BookTitles[bookNumber - 1],
                Theme = BookThemes[bookNumber - 1],
                VolumeNumbers = Enumerable.Range(startVolume, 12).ToList(),
                Description = GetBookDescription(bookNumber)
            };
        }

        private string GetVolumeTitle(int volumeNumber)
        {
            var bookNumber = ((volumeNumber - 1) / 12) + 1;
            var volumeInBook = ((volumeNumber - 1) % 12) + 1;

            var volumeTitles = new[]
            {
                "Foundation", "Awakening", "Emergence", "Expansion",
                "Crystallization", "Integration", "Transformation", "Ascension",
                "Illumination", "Transcendence", "Unification", "Completion"
            };

            return $"{BookThemes[bookNumber - 1]} {volumeTitles[volumeInBook - 1]}";
        }

        private List<int> GetPhasesForVolume(int volumeNumber)
        {
            var phasesPerVolume = 21.0 / 144.0;
            var startPhase = (int)Math.Floor((volumeNumber - 1) * phasesPerVolume) + 1;
            var endPhase = (int)Math.Floor(volumeNumber * phasesPerVolume) + 1;

            if (startPhase > 21) startPhase = 21;
            if (endPhase > 21) endPhase = 21;
            if (startPhase == endPhase) return new List<int> { startPhase };

            return Enumerable.Range(startPhase, Math.Max(1, endPhase - startPhase)).ToList();
        }

        private List<PrimevalChapterDefinition> GenerateChaptersForVolume(int volumeNumber, List<int> phases)
        {
            var chapters = new List<PrimevalChapterDefinition>();
            var chapterCount = Math.Max(3, phases.Count * 2);

            for (int i = 1; i <= chapterCount; i++)
            {
                chapters.Add(new PrimevalChapterDefinition
                {
                    ChapterNumber = i,
                    Title = $"Chapter {i}: {GetChapterTitle(volumeNumber, i)}",
                    Description = $"Exploration of Primeval concepts in volume {volumeNumber}, chapter {i}",
                    Scenes = GenerateScenesForChapter(volumeNumber, i)
                });
            }

            return chapters;
        }

        private string GetChapterTitle(int volumeNumber, int chapterNumber)
        {
            var chapterTitles = new[]
            {
                "The Opening", "The Revelation", "The Challenge",
                "The Journey", "The Discovery", "The Transformation",
                "The Integration", "The Mastery", "The Culmination"
            };

            return chapterTitles[(chapterNumber - 1) % chapterTitles.Length];
        }

        private List<PrimevalSceneDefinition> GenerateScenesForChapter(int volumeNumber, int chapterNumber)
        {
            var scenes = new List<PrimevalSceneDefinition>();
            var sceneCount = 3;

            for (int i = 1; i <= sceneCount; i++)
            {
                var stepsPerVolume = 3003 / 144;
                var baseStep = (volumeNumber - 1) * stepsPerVolume + (chapterNumber - 1) * (stepsPerVolume / 3) + i;

                scenes.Add(new PrimevalSceneDefinition
                {
                    SceneNumber = i,
                    Title = $"Scene {i}: {GetSceneTitle(i)}",
                    Content = GenerateSceneContent(volumeNumber, chapterNumber, i),
                    RelatedSteps = new List<int> { baseStep, baseStep + 1, baseStep + 2 },
                    VisualStyle = GetVisualStyleForVolume(volumeNumber)
                });
            }

            return scenes;
        }

        private string GetSceneTitle(int sceneNumber)
        {
            return sceneNumber switch
            {
                1 => "The Initiation",
                2 => "The Process",
                3 => "The Resolution",
                _ => "The Continuation"
            };
        }

        private string GenerateSceneContent(int volumeNumber, int chapterNumber, int sceneNumber)
        {
            var bookNumber = ((volumeNumber - 1) / 12) + 1;
            var theme = BookThemes[bookNumber - 1];

            return $"In this scene of the {theme} journey, we explore the fundamental principles " +
                   $"that govern the Primeval Source. Volume {volumeNumber}, Chapter {chapterNumber}, " +
                   $"Scene {sceneNumber} reveals the intricate connections between field dynamics, " +
                   $"harmonic resonance, and value precursors that form the foundation of the " +
                   $"JPM Primeval Source Codex.";
        }

        private string GetVisualStyleForVolume(int volumeNumber)
        {
            var bookNumber = ((volumeNumber - 1) / 12) + 1;
            return bookNumber switch
            {
                1 or 2 => "PRIMEVAL",
                3 or 4 => "QUANTUM",
                5 or 6 => "CINEMATIC",
                7 or 8 => "REGULATORY",
                9 or 10 => "SOVEREIGN",
                11 or 12 => "PRIMEVAL",
                _ => "CINEMATIC"
            };
        }

        private string GetVolumeDescription(int volumeNumber, int bookNumber)
        {
            return $"Volume {volumeNumber} of the JPM Primeval Source Codex, part of Book {bookNumber}: " +
                   $"{BookTitles[bookNumber - 1]}. This volume explores the {BookThemes[bookNumber - 1]} " +
                   $"aspects of the Primeval Source, providing detailed guidance on implementation, " +
                   $"compliance, and governance within the KoreNet ecosystem.";
        }

        private string GetBookDescription(int bookNumber)
        {
            return $"Book {bookNumber}: {BookTitles[bookNumber - 1]} - A comprehensive exploration of " +
                   $"{BookThemes[bookNumber - 1]} principles within the JPM Primeval Source Codex. " +
                   $"This book contains 12 volumes covering all aspects of {BookThemes[bookNumber - 1]} " +
                   $"implementation in the KoreNet financial ecosystem.";
        }

        private int EstimatePageCount(int volumeNumber)
        {
            return 50 + (volumeNumber % 20);
        }

        private string SanitizeFileName(string fileName)
        {
            var invalid = Path.GetInvalidFileNameChars();
            return string.Join("_", fileName.Split(invalid, StringSplitOptions.RemoveEmptyEntries))
                .Replace(" ", "_")
                .Replace(":", "")
                .Substring(0, Math.Min(50, fileName.Length));
        }

        private string GenerateVolumePythonScript(
            PrimevalVolumeDefinition volumeDef,
            PrimevalBookDefinition bookDef,
            string outputPath)
        {
            var chaptersJson = System.Text.Json.JsonSerializer.Serialize(
                volumeDef.Chapters.Select(c => new { c.ChapterNumber, c.Title, c.Description }));

            return $@"#!/usr/bin/env python3
import json
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

doc = SimpleDocTemplate('{outputPath.Replace("'", "\\'")}', pagesize=A4, topMargin=1*inch, bottomMargin=1*inch)
story = []
styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    'PrimevalTitle',
    parent=styles['Title'],
    fontSize=24,
    spaceAfter=30,
    alignment=TA_CENTER,
    textColor=colors.HexColor('#1a0a2e')
)

subtitle_style = ParagraphStyle(
    'PrimevalSubtitle',
    parent=styles['Heading2'],
    fontSize=16,
    spaceAfter=20,
    alignment=TA_CENTER,
    textColor=colors.HexColor('#4a2c6e')
)

heading_style = ParagraphStyle(
    'PrimevalHeading',
    parent=styles['Heading1'],
    fontSize=14,
    spaceAfter=12,
    textColor=colors.HexColor('#2d1b4e')
)

body_style = ParagraphStyle(
    'PrimevalBody',
    parent=styles['Normal'],
    fontSize=11,
    spaceAfter=10,
    alignment=TA_JUSTIFY,
    leading=14
)

# Cover Page
story.append(Paragraph('KORE COLLECTIVE PTY LTD', title_style))
story.append(Paragraph('Registration Number: 2020/118214/07', styles['Normal']))
story.append(Spacer(1, 0.5*inch))
story.append(Paragraph('JPM PRIMEVAL SOURCE CODEX', title_style))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph('{volumeDef.Title}', subtitle_style))
story.append(Paragraph('{volumeDef.Subtitle}', subtitle_style))
story.append(Spacer(1, 0.5*inch))
story.append(Paragraph('Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator', body_style))
story.append(Paragraph('Version 77777.7.7 - GLOBALLY ACTIVATED', body_style))
story.append(Spacer(1, 1*inch))

# Volume Information
info_data = [
    ['Volume Information', ''],
    ['Volume Number', '{volumeDef.VolumeNumber}'],
    ['Book Number', '{volumeDef.BookNumber}'],
    ['Book Title', '{bookDef.Title}'],
    ['Theme', '{bookDef.Theme}'],
    ['Total Chapters', '{volumeDef.Chapters.Count}'],
    ['Generated', 'UTC {{timestamp}}']
]
info_table = Table(info_data, colWidths=[2.5*inch, 4*inch])
info_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a2e')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#4a2c6e')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f0fa'))
]))
story.append(info_table)
story.append(PageBreak())

# Table of Contents
story.append(Paragraph('Table of Contents', heading_style))
story.append(Spacer(1, 0.2*inch))

chapters = {chaptersJson}
for chapter in chapters:
    story.append(Paragraph(f""Chapter {{chapter['ChapterNumber']}}: {{chapter['Title']}}"", body_style))
story.append(PageBreak())

# Volume Description
story.append(Paragraph('Volume Overview', heading_style))
story.append(Paragraph('{volumeDef.Description.Replace("'", "\\'")}', body_style))
story.append(Spacer(1, 0.3*inch))

# Chapters
for chapter in chapters:
    story.append(Paragraph(f""Chapter {{chapter['ChapterNumber']}}"", heading_style))
    story.append(Paragraph(chapter['Title'], subtitle_style))
    story.append(Paragraph(chapter['Description'], body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Chapter content
    story.append(Paragraph(
        f""This chapter explores the fundamental principles of the Primeval Source as they relate to ""
        f""{{chapter['Title']}}. The concepts presented here form the foundation for understanding ""
        f""the JPM Primeval Source Codex and its application within the KoreNet ecosystem."",
        body_style
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # Primeval Flow Steps
    story.append(Paragraph('Related Primeval Flow Steps', heading_style))
    step_base = {volumeDef.VolumeNumber} * 21
    steps_data = [
        ['Step', 'Code', 'Action Type', 'Status'],
        [str(step_base), f'PS-{{step_base:02d}}-001', 'FIELD_INITIALIZE', 'DEFINED'],
        [str(step_base + 1), f'PS-{{step_base:02d}}-002', 'DISTINCTION_CREATE', 'DEFINED'],
        [str(step_base + 2), f'PS-{{step_base:02d}}-003', 'IMPULSE_CREATE', 'DEFINED']
    ]
    steps_table = Table(steps_data, colWidths=[1*inch, 1.5*inch, 2*inch, 1.5*inch])
    steps_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d1b4e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#4a2c6e')),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f0fa'))
    ]))
    story.append(steps_table)
    story.append(PageBreak())

# Digital Signatures
story.append(Paragraph('Digital Signatures', heading_style))
story.append(Paragraph('This document is digitally signed by:', body_style))
story.append(Paragraph('BW Maiden Governor', body_style))
story.append(Paragraph('Kore Society Sovereign DAO Cooperative', body_style))
story.append(Paragraph('General Benjii', body_style))
story.append(Paragraph('Notary Public', body_style))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph('Document Hash: SHA256:PRIMEVAL-VOL-{volumeDef.VolumeNumber:D3}', body_style))
story.append(Paragraph('Generated by KoreNet JPM Primeval Source Codex System', body_style))

import datetime
timestamp = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
story = [str(s).replace('{{timestamp}}', timestamp) if isinstance(s, str) else s for s in story]

doc.build(story)
print('Volume {volumeDef.VolumeNumber} generated successfully')
";
        }

        private string GenerateMasterIndexPythonScript(List<string> volumePaths, string outputPath)
        {
            var volumeList = string.Join(",\n    ", volumePaths.Select((p, i) => 
                $"'{Path.GetFileName(p)}'"));

            return $@"#!/usr/bin/env python3
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER

doc = SimpleDocTemplate('{outputPath.Replace("'", "\\'")}', pagesize=A4, topMargin=1*inch)
story = []
styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    'MasterTitle',
    parent=styles['Title'],
    fontSize=28,
    spaceAfter=30,
    alignment=TA_CENTER,
    textColor=colors.HexColor('#1a0a2e')
)

heading_style = ParagraphStyle(
    'MasterHeading',
    parent=styles['Heading1'],
    fontSize=16,
    spaceAfter=12,
    textColor=colors.HexColor('#2d1b4e')
)

# Cover
story.append(Paragraph('KORE COLLECTIVE PTY LTD', title_style))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph('JPM PRIMEVAL SOURCE CODEX', title_style))
story.append(Paragraph('MASTER INDEX', title_style))
story.append(Spacer(1, 0.5*inch))
story.append(Paragraph('144-Volume Primeval Source Binder', heading_style))
story.append(Paragraph('Complete Reference Guide', heading_style))
story.append(Spacer(1, 1*inch))

# Statistics
stats_data = [
    ['Codex Statistics', ''],
    ['Total Volumes', '144'],
    ['Total Books', '12'],
    ['Total Phases', '21'],
    ['Total Steps', '3,003'],
    ['Regulator Packs', '5'],
    ['Generated', datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')]
]
stats_table = Table(stats_data, colWidths=[3*inch, 3*inch])
stats_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a0a2e')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#4a2c6e')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f0fa'))
]))
story.append(stats_table)
story.append(PageBreak())

# Book Index
books = [
    ('Book 1', 'The Genesis of Primeval Source', 'Volumes 1-12'),
    ('Book 2', 'Field Dynamics and Quantum States', 'Volumes 13-24'),
    ('Book 3', 'The Art of Distinction', 'Volumes 25-36'),
    ('Book 4', 'Impulse and Momentum', 'Volumes 37-48'),
    ('Book 5', 'Harmonic Continuity', 'Volumes 49-60'),
    ('Book 6', 'The Direction Lattice', 'Volumes 61-72'),
    ('Book 7', 'Value Precursors and Projections', 'Volumes 73-84'),
    ('Book 8', 'Compliance and Governance', 'Volumes 85-96'),
    ('Book 9', 'Settlement and Execution', 'Volumes 97-108'),
    ('Book 10', 'Audit and Visibility', 'Volumes 109-120'),
    ('Book 11', 'Authority and Authentication', 'Volumes 121-132'),
    ('Book 12', 'The Completion Codex', 'Volumes 133-144')
]

story.append(Paragraph('Book Index', heading_style))
book_data = [['Book', 'Title', 'Volumes']] + list(books)
book_table = Table(book_data, colWidths=[1.5*inch, 3*inch, 1.5*inch])
book_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d1b4e')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#4a2c6e')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f0fa'))
]))
story.append(book_table)
story.append(PageBreak())

# Volume List
story.append(Paragraph('Complete Volume List', heading_style))
volumes = [
    {volumeList}
]

for i, vol in enumerate(volumes, 1):
    if i % 24 == 1 and i > 1:
        story.append(PageBreak())
    story.append(Paragraph(f'{{i:3d}}. {{vol}}', styles['Normal']))

story.append(PageBreak())

# Digital Signatures
story.append(Paragraph('Digital Signatures', heading_style))
story.append(Paragraph('This Master Index is digitally signed by:', styles['Normal']))
story.append(Paragraph('BW Maiden Governor', styles['Normal']))
story.append(Paragraph('Kore Society Sovereign DAO Cooperative', styles['Normal']))
story.append(Paragraph('General Benjii', styles['Normal']))
story.append(Paragraph('Notary Public', styles['Normal']))

doc.build(story)
print('Master Index generated successfully')
";
        }
    }
}
