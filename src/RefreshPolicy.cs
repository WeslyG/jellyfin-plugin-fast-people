namespace Jellyfin.Plugin.FastPeople;

internal sealed class RefreshPolicy
{
    private readonly Lock _gate = new();
    private readonly Dictionary<Guid, DateTime> _recent = new();

    internal static bool IsDue(bool locked, string? bio, bool image, DateTime last, DateTime now) =>
        !locked && (!image || string.IsNullOrWhiteSpace(bio)) && now - last >= TimeSpan.FromDays(3);

    // One shared window for all viewers. Only item IDs and timestamps are retained.
    internal bool TryReserve(Guid id, DateTime now)
    {
        lock (_gate)
        {
            var count = 0;
            foreach (var (key, timestamp) in _recent)
            {
                var age = now - timestamp;
                if (age >= TimeSpan.FromMinutes(10) || age < TimeSpan.Zero)
                {
                    _recent.Remove(key);
                }
                else if (age < TimeSpan.FromMinutes(1))
                {
                    count++;
                }
            }

            return count < 30 && _recent.TryAdd(id, now);
        }
    }
}
