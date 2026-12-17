using System.Security.Claims;
using Jellyfin.Plugin.FastPeople;
using Xunit;

namespace FastPeople.Tests;

public class PolicyTests
{
    private static readonly DateTime Now = DateTime.UnixEpoch.AddYears(50);

    [Theory]
    [InlineData(false, "Bio", true, 60, false)]
    [InlineData(false, "Bio", false, 3, true)]
    [InlineData(false, " ", true, 3, true)]
    [InlineData(false, null, true, 2, false)]
    [InlineData(false, null, false, 60, true)]
    [InlineData(true, null, false, 60, false)]
    public void RefreshOnlyStaleIncompleteUnlockedCards(
        bool locked, string bio, bool image, int days, bool expected)
    {
        Assert.Equal(expected, RefreshPolicy.IsDue(locked, bio, image, Now.AddDays(-days), Now));
    }

    [Fact]
    public void SimultaneousViewsScheduleOnlyOnceAndRetryLater()
    {
        var gate = new RefreshPolicy();
        var person = Guid.NewGuid();
        var accepted = 0;
        Parallel.For(0, 32, i =>
        {
            if (gate.TryReserve(person, Now)) Interlocked.Increment(ref accepted);
        });
        Assert.Equal(1, accepted);
        Assert.True(gate.TryReserve(Guid.NewGuid(), Now));
        Assert.False(gate.TryReserve(person, Now.AddMinutes(9)));
        Assert.True(gate.TryReserve(person, Now.AddMinutes(10)));
    }

    [Fact]
    public void BurstHasABoundAndRecovers()
    {
        var gate = new RefreshPolicy();
        for (int i = 0; i < 30; i++) Assert.True(gate.TryReserve(Guid.NewGuid(), Now));
        Assert.False(gate.TryReserve(Guid.NewGuid(), Now));
        Assert.True(gate.TryReserve(Guid.NewGuid(), Now.AddMinutes(1)));
    }

    [Fact]
    public void OnlyServeTheCurrentProfileOrAnExplicitAdminApiRequest()
    {
        var id = Guid.NewGuid();
        var other = Guid.NewGuid();
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            [new Claim("Jellyfin-UserId", id.ToString("N"))], "test"));
        Assert.Equal(id, Viewer.Resolve(principal, null));
        Assert.Equal(id, Viewer.Resolve(principal, id));
        Assert.Equal(id, Viewer.Resolve(principal, Guid.Empty));
        Assert.Null(Viewer.Resolve(principal, other));
        Assert.Null(Viewer.Resolve(new ClaimsPrincipal(), id));

        var key = new ClaimsIdentity([new Claim("Jellyfin-IsApiKey", "True")], "test");
        Assert.Null(Viewer.Resolve(new ClaimsPrincipal(key), id));
        key.AddClaim(new Claim(ClaimTypes.Role, "Administrator"));
        Assert.Equal(id, Viewer.Resolve(new ClaimsPrincipal(key), id));
        Assert.Null(Viewer.Resolve(new ClaimsPrincipal(key), null));
    }
}
