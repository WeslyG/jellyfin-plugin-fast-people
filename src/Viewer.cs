using System.Security.Claims;

namespace Jellyfin.Plugin.FastPeople;

internal static class Viewer
{
    // Only handle unambiguous requests. Let Jellyfin decide every other case,
    // including an administrator viewing a different user's library.
    internal static Guid? Resolve(ClaimsPrincipal user, Guid? requested)
    {
        if (user.Identity?.IsAuthenticated != true)
        {
            return null;
        }

        if (Guid.TryParse(user.FindFirst("Jellyfin-UserId")?.Value, out var current)
            && current != Guid.Empty)
        {
            return requested is null || requested == Guid.Empty || requested == current ? current : null;
        }

        return requested is Guid target && target != Guid.Empty
            && user.IsInRole("Administrator")
            && user.HasClaim("Jellyfin-IsApiKey", bool.TrueString)
            ? target : null;
    }
}
