using MediaBrowser.Controller.Dto;
using MediaBrowser.Controller.Entities;
using MediaBrowser.Controller.Library;
using MediaBrowser.Controller.Providers;
using MediaBrowser.Model.Entities;
using MediaBrowser.Model.IO;
using MediaBrowser.Model.Providers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.Extensions.Logging;

namespace Jellyfin.Plugin.FastPeople;

internal sealed class PersonFilter(
    IUserManager users,
    ILibraryManager library,
    IDtoService dto,
    IProviderManager providers,
    IFileSystem files,
    RefreshPolicy policy,
    ILogger<PersonFilter> logger) : IAsyncActionFilter
{
    public async Task OnActionExecutionAsync(ActionExecutingContext context, ActionExecutionDelegate next)
    {
        if (!context.ModelState.IsValid || !HttpMethods.IsGet(context.HttpContext.Request.Method)
            || !context.ActionArguments.TryGetValue("itemId", out var value)
            || value is not Guid itemId || itemId == Guid.Empty)
        {
            await next().ConfigureAwait(false);
            return;
        }

        context.ActionArguments.TryGetValue("userId", out var requested);
        var viewer = Viewer.Resolve(context.HttpContext.User, requested as Guid?);
        if (viewer is not Guid userId || users.GetUserById(userId) is not { } user
            || library.GetItemById<BaseItem>(itemId, user) is not Person person)
        {
            await next().ConfigureAwait(false);
            return;
        }

        // Use the same user-scoped DTO as UserLibraryController. Do not share it between requests.
        var result = dto.GetBaseItemDto(person, new DtoOptions(), user);
        context.Result = new OkObjectResult(result);
        QueueIfNeeded(person);
    }

    private void QueueIfNeeded(Person person)
    {
        try
        {
            var now = DateTime.UtcNow;
            var hasPhoto = person.HasImage(ImageType.Primary, 0);
            if (!RefreshPolicy.IsDue(person.IsLocked, person.Overview, hasPhoto, person.DateLastRefreshed, now)
                || !policy.TryReserve(person.Id, now)
                || providers.GetRefreshProgress(person.Id).HasValue)
            {
                return;
            }

            var pending = providers.GetRefreshQueue();
            if (pending.Count >= 32 || pending.Contains(person.Id))
            {
                return;
            }

            var options = new MetadataRefreshOptions(new DirectoryService(files))
            {
                MetadataRefreshMode = string.IsNullOrWhiteSpace(person.Overview)
                    ? MetadataRefreshMode.FullRefresh : MetadataRefreshMode.ValidationOnly,
                ImageRefreshMode = hasPhoto ? MetadataRefreshMode.ValidationOnly : MetadataRefreshMode.FullRefresh,
                ForceSave = true
            };
            providers.QueueRefresh(person.Id, options, RefreshPriority.Low);
            logger.LogDebug("Queued a background person refresh for {ItemId}", person.Id);
        }
        catch (Exception ex)
        {
            // A failed optional refresh must not suppress an otherwise valid response.
            logger.LogWarning(ex, "Could not queue background refresh for {ItemId}", person.Id);
        }
    }
}
