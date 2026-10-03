using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Document centre — lists server-issued documents and downloads raw bytes.
/// Local copies are saved into app-private storage only.
/// </summary>
public partial class DocumentsViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public DocumentsViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<DocumentDescriptor> Documents { get; } = new();

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            var result = await _api.GetDocumentsAsync();
            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            Documents.Clear();
            foreach (var doc in result.Data) Documents.Add(doc);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load documents: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task DownloadAsync(DocumentDescriptor doc)
    {
        if (doc is null || IsBusy) return;
        try
        {
            IsBusy = true;
            var bytes = await _api.DownloadDocumentAsync(doc.DownloadUrl);
            if (bytes is null)
            {
                await ShowError("Document could not be retrieved from the server.");
                return;
            }

            var fileName = string.IsNullOrWhiteSpace(doc.Name) ? $"{doc.Id}.pdf" : doc.Name;
            var path = Path.Combine(FileSystem.AppDataDirectory, "documents", fileName);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            await File.WriteAllBytesAsync(path, bytes);

            await Launcher.Default.OpenAsync(new OpenFileRequest(doc.Name, new ReadOnlyFile(path)));
        }
        catch (Exception ex)
        {
            await ShowError($"Document download failed: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }
}
