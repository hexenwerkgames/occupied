namespace ToiletEscape.Web;

/// <summary>
/// Water levels of the sink (0..1), the floor puddle (0..1) and the room (metres above the floor).
/// Running faucet + open drain = small pool around the drain; clogged drain = the basin fills, overflows,
/// the puddle covers the floor, then the room fills up - over eye height means drowning.
/// The room never drains (the door gap is too thin); turning the faucet off stops the rise.
/// </summary>
public sealed class WaterSim
{
    public const double PoolLevel = 0.12;          // faucet on, drain open
    private const double FillPerSecond = 0.035;    // clogged: ~30 s until the basin is full
    private const double DrainPerSecond = 0.10;
    private const double PoolEasePerSecond = 0.25;
    private const double FloorPerSecond = 0.025;   // overflow: puddle covers the floor after ~40 s
    private const double RoomPerSecond = 0.012;    // then ~2 min until eye height (exaggerated, it's a game)
    public const double RoomMax = 2.4;             // just under the ceiling
    private const double BrokenRimLevel = 0.8;

    public double Sink { get; private set; }
    public double Floor { get; private set; }
    public double Room { get; private set; }
    public bool Overflowing { get; private set; }

    /// <param name="brokenRim">a piece of the rim is missing: the basin overflows earlier, through the gap</param>
    public void Step(double dt, bool faucetOn, bool clogged, bool brokenRim = false)
    {
        Overflowing = false;
        var full = brokenRim ? BrokenRimLevel : 1;
        if (faucetOn && clogged)
        {
            Sink = Math.Min(full, Sink + FillPerSecond * dt);
            if (Sink >= full)
            {
                Overflowing = true;
                if (Floor < 1) Floor = Math.Min(1, Floor + FloorPerSecond * dt);
                else Room = Math.Min(RoomMax, Room + RoomPerSecond * dt);
            }
        }
        else if (faucetOn)
        {
            // the drain keeps up: the level settles at a small pool (drains down if it was higher)
            Sink = Sink < PoolLevel
                ? Math.Min(PoolLevel, Sink + PoolEasePerSecond * dt)
                : Math.Max(PoolLevel, Sink - DrainPerSecond * dt);
        }
        else if (!clogged)
        {
            Sink = Math.Max(0, Sink - DrainPerSecond * dt);
        }
        // faucet off + clogged: the water just stands
    }
}
