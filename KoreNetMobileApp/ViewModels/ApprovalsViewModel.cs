using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Maker/checker approval centre. Approve/Reject decisions go to the backend —
/// the app never mutates payment status locally. Biometric step-up gates the
/// decision submit; backend policy remains authoritative.
/// </summary>
public partial class ApprovalsViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;
    private readonly IBiometricService _biometric;

    private readonly IActingEntityService _entity;
    private string? _loadedEntity;

    public ApprovalsViewModel(IKoreNetApiService api, IBiometricService biometric, IActingEntityService entity)
    {
        _api = api;
        _biometric = biometric;
        _entity = entity;
    }

    public ObservableCollection<ApprovalItem> Pending { get; } = new();

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            Pending.Clear();
            _loadedEntity = null;
            if (_entity.CurrentEntityId is null && _entity.Organisations.Count > 0)
            {
                ErrorMessage = "Choose your organisation in Settings, then refresh approvals.";
                return;
            }
            var requestedEntity = _entity.CurrentEntityId;
            var result = await _api.GetPendingApprovalsAsync();
            if (!OrganisationScope.Matches(requestedEntity, _entity.CurrentEntityId))
            {
                ErrorMessage = "Organisation changed. Refresh approvals.";
                return;
            }
            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            _loadedEntity = requestedEntity;
            foreach (var approval in result.Data)
            {
                approval.ActingEntity ??= _entity.Current?.LegalName;
                Pending.Add(approval);
            }
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load approvals: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task DecideAsync(ApprovalItem approval)
    {
        if (approval is null || IsBusy) return;

        var reviewedEntity = _loadedEntity;
        bool StillCurrent() => Pending.Contains(approval) &&
            OrganisationScope.Matches(reviewedEntity, _entity.CurrentEntityId);
        if (!StillCurrent())
        {
            Pending.Clear();
            ErrorMessage = "Refresh approvals for the current organisation.";
            return;
        }

        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        if (page is null) return;

        var subject = $"{approval.SubjectType} {approval.SubjectId}";
        var choice = await page.DisplayActionSheetAsync("Review " + subject, "Cancel", null, "Approve", "Reject");
        if (choice is not ("Approve" or "Reject")) return;
        var approve = choice == "Approve";
        var confirmed = await page.DisplayAlertAsync(
            approval.Amount.HasValue
                ? $"{choice} {approval.Amount:N2} {approval.Currency}?"
                : $"{choice} {subject}?",
            (approval.ActingEntity is null ? "" : $"Organisation: {approval.ActingEntity}\n") +
            $"Initiated by {approval.InitiatedBy ?? "unknown"}" +
            (approval.Beneficiary is not null ? $"\nTo {approval.Beneficiary}" : string.Empty) +
            $"\nApprovals {approval.ApprovalsRecorded}/{approval.ApprovalsRequired}" +
            "\n\nThis decision is recorded server-side.",
            choice, "Cancel");
        if (!confirmed) return;

        // Step-up authentication before submitting the decision.
        var bio = await _biometric.AuthenticateAsync(
            approve ? "Confirm approval" : "Confirm rejection");
        if (!bio.Succeeded)
        {
            if (bio.Kind == BiometricResultKind.Error)
                await ShowError($"Step-up authentication failed: {bio.Error}");
            return; // Cancelled / unavailable — do not submit.
        }

        if (!StillCurrent())
        {
            Pending.Clear();
            ErrorMessage = "Organisation or inbox changed. No decision was sent. Refresh approvals.";
            return;
        }

        // Deterministic idempotency scope — a retried decision collapses to one
        // backend record rather than duplicating the decision.
        var scope = $"approval-decision:{approval.Id}:{(approve ? "approve" : "reject")}";

        if (reviewedEntity is not null)
            scope = $"organisation:{Uri.EscapeDataString(reviewedEntity)}:{scope}";

        try
        {
            IsBusy = true;
            var result = await _api.DecideApprovalAsync(approval.Id, approve, comment: null, scope);
            if (!result.Success)
            {
                await ShowError($"Decision could not be confirmed: {(result.Error?.UserMessage ?? "Request failed")}");
                return;
            }

            Pending.Remove(approval);
        }
        catch (Exception ex)
        {
            await ShowError($"Decision could not be submitted: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }
}
