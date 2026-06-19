namespace KoreNet.JPM.Genesis.Module.Services.Binders;

// ============================================================================
// 33-VOLUME GENESIS BINDER SERVICE
// ============================================================================

public interface IGenesisBinder33VolumeService
{
    Task<GenesisBinderResult> GenerateAllVolumesAsync(GenesisBinderRequest request);
    Task<GenesisBinderResult> GenerateVolumeAsync(int volumeNumber, VolumeGenerationRequest request);
    Task<GenesisBinderResult> GetVolumeContentAsync(int volumeNumber);
    Task<GenesisBinderResult> GetVolumeMetadataAsync(int volumeNumber);
    Task<GenesisBinderResult> ValidateVolumeIntegrityAsync(int volumeNumber);
    Task<GenesisBinderResult> ExportVolumeAsync(int volumeNumber, string format);
    Task<GenesisBinderResult> GetBinderStatusAsync();
    Task<GenesisBinderResult> GenerateBinderIndexAsync();
    Task<GenesisBinderResult> GenerateBinderTableOfContentsAsync();
}

// ============================================================================
// GENESIS PDF GENERATOR SERVICE
// ============================================================================

public interface IGenesisPDFGeneratorService
{
    Task<PDFGenerationResult> GenerateGenesisPDFAsync(GenesisPDFRequest request);
    Task<PDFGenerationResult> GenerateVolumePDFAsync(int volumeNumber, VolumePDFRequest request);
    Task<PDFGenerationResult> GenerateRegulatorPDFAsync(string regulatorId, RegulatorPDFRequest request);
    Task<PDFGenerationResult> GenerateFlowPDFAsync(string flowId, FlowPDFRequest request);
    Task<PDFGenerationResult> MergePDFsAsync(string[] pdfPaths, string outputPath);
    Task<PDFGenerationResult> AddWatermarkAsync(string pdfPath, string watermarkText);
    Task<PDFGenerationResult> AddDigitalSignatureAsync(string pdfPath, DigitalSignatureRequest signature);
    Task<PDFGenerationResult> GenerateInteractivePDFAsync(InteractivePDFRequest request);
}

// ============================================================================
// CINEMATIC PDF SERVICE
// ============================================================================

public interface ICinematicPDFService
{
    Task<CinematicPDFResult> CreateCinematicVolumeAsync(int volumeNumber, CinematicVolumeRequest request);
    Task<CinematicPDFResult> AddCinematicTransitionAsync(string pdfId, CinematicTransition transition);
    Task<CinematicPDFResult> AddAnimatedElementAsync(string pdfId, AnimatedElement element);
    Task<CinematicPDFResult> AddInteractiveChartAsync(string pdfId, InteractiveChart chart);
    Task<CinematicPDFResult> AddVideoEmbedAsync(string pdfId, VideoEmbed video);
    Task<CinematicPDFResult> AddAudioNarrationAsync(string pdfId, AudioNarration narration);
    Task<CinematicPDFResult> GenerateCinematicPreviewAsync(string pdfId);
    Task<CinematicPDFResult> ExportCinematicPDFAsync(string pdfId, CinematicExportOptions options);
}

// ============================================================================
// BINDER RESULT MODELS
// ============================================================================

public record GenesisBinderResult(bool Success, string BinderId, object BinderData, string Message, int? VolumeCount = null);
public record PDFGenerationResult(bool Success, string PDFId, string FilePath, long FileSize, string Message);
public record CinematicPDFResult(bool Success, string CinematicId, object CinematicData, string Message);

// ============================================================================
// BINDER REQUEST MODELS
// ============================================================================

public record GenesisBinderRequest(string GenesisId, string BinderTitle, string[] IncludedVolumes, Dictionary<string, object> BinderOptions);
public record VolumeGenerationRequest(int VolumeNumber, string VolumeTitle, VolumeContent Content, VolumeStyle Style);
public record VolumeContent(string Introduction, string[] Chapters, string[] Sections, string Conclusion, Dictionary<string, object> Appendices);
public record VolumeStyle(string Theme, string FontFamily, string ColorScheme, string HeaderStyle, string FooterStyle);

public record GenesisPDFRequest(string GenesisId, string Title, string[] Sections, PDFOptions Options);
public record VolumePDFRequest(int VolumeNumber, string Title, VolumeContent Content, PDFOptions Options);
public record RegulatorPDFRequest(string RegulatorId, string RegulatorName, object RegulatorData, PDFOptions Options);
public record FlowPDFRequest(string FlowId, string FlowName, FlowStep[] Steps, PDFOptions Options);
public record PDFOptions(string PageSize, string Orientation, bool IncludeTableOfContents, bool IncludeIndex, bool IncludeWatermark, string WatermarkText);
public record DigitalSignatureRequest(string SignatoryName, string SignatoryTitle, string SignatureImage, DateTime SignatureDate);
public record InteractivePDFRequest(string Title, InteractiveElement[] Elements, NavigationOptions Navigation);
public record InteractiveElement(string ElementId, string ElementType, object ElementData, string[] Actions);
public record NavigationOptions(bool IncludeBookmarks, bool IncludeLinks, bool IncludeButtons, string NavigationStyle);

public record CinematicVolumeRequest(int VolumeNumber, string Title, CinematicScene[] Scenes, CinematicStyle Style);
public record CinematicScene(string SceneId, string SceneTitle, string[] Content, CinematicTransition Transition, TimeSpan Duration);
public record CinematicTransition(string TransitionType, TimeSpan Duration, Dictionary<string, object> Parameters);
public record AnimatedElement(string ElementId, string AnimationType, object AnimationData, TimeSpan Duration, int RepeatCount);
public record InteractiveChart(string ChartId, string ChartType, object ChartData, string[] InteractiveFeatures);
public record VideoEmbed(string VideoId, string VideoUrl, TimeSpan StartTime, TimeSpan EndTime, bool AutoPlay);
public record AudioNarration(string AudioId, string AudioUrl, TimeSpan Duration, string[] Chapters);
public record CinematicExportOptions(string Format, string Quality, bool IncludeInteractivity, bool IncludeAudio, bool IncludeVideo);

// ============================================================================
// FLOW STEP MODEL FOR PDF GENERATION
// ============================================================================

public record FlowStep(int StepNumber, string StepName, string Description, string[] Actions, string[] Validations, Dictionary<string, object> Metadata);
