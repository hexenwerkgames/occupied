namespace ToiletEscape.Web;

/// <summary>What the water sources are doing right now (from the game state).</summary>
public readonly record struct WaterInput(
    bool FaucetOn, bool SinkClogged, bool SinkBroken, bool FlushJammed, bool ToiletClogged);

/// <summary>
/// Water levels: sink basin (0..1), toilet bowl (0 = normal, 0.5 = clogged, 1 = brim-full), one floor puddle per
/// source (0..1) and the room (metres above the floor).
/// Sink: running faucet + open drain = small pool; clogged drain = the basin fills and overflows; a broken basin
/// holds nothing, the water runs over the break onto the floor at once.
/// Toilet: a jammed flush keeps running; with the toilet clogged the bowl fills up and overflows.
/// Once a puddle covers the floor and its source keeps running, the room fills (faster with both sources).
/// The room never drains (the door gap is too thin); stopping the sources stops the rise.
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

    public const double ToiletFree = 0.03;         // normal standing water
    public const double ToiletClogged = 0.5;       // the colleagues' paper: water stands high
    private const double ToiletFillPerSecond = 0.04;   // jammed flush, clogged: brim-full after ~12 s
    private const double ToiletSinkPerSecond = 0.01;   // clogged: seeps away very slowly
    private const double ToiletDrainPerSecond = 0.15;
    public const double ToiletBrim = 0.8;           // from here a flush spills over (a clogged flush leaves 0.92, seeps ~12 s back below)
    private const double FlushSurge = 0.92;         // clogged flush: up to just under the rim
    private const double FlushSpill = 0.12;         // brim-full flush: this much puddle in front of the toilet
    private const double FlushEmptied = 0.004;      // free flush: sucked down to a film ...
    private const double FlushRefillDelay = 1.6;    // ... stays down while the cistern runs ...
    private const double ToiletRefillPerSecond = 0.012;   // ... then the bowl refills (~2.5 s)
    // Flood above the rim: the bowl is part of the room water. A free drain only lets water through while
    // the flush runs (a flap down in the pipe opens - against rats): each flush takes a little of the flood,
    // much less than bailing with the mug (BailMetres 0.12). A jammed flush keeps the flap open.
    public const double ToiletRimMetres = 0.40;
    private const double FloodFlushMetres = 0.035;
    private const double FloodFlushSeconds = 6.0;
    private const double FloodJammedPerSecond = 0.002;
    private double refillDelay;

    public double Sink { get; private set; }
    public double Toilet { get; private set; } = ToiletClogged;
    public double FloorSink { get; private set; }
    public double FloorToilet { get; private set; }
    public double Room { get; private set; }
    public bool SinkOverflowing { get; private set; }
    public bool ToiletOverflowing { get; private set; }
    /// <summary>The flood stands above the toilet rim: bowl and room are one water.</summary>
    public bool Submerged => Room >= ToiletRimMetres;
    /// <summary>Flood draining through the toilet right now (a flush running, or jammed).</summary>
    public bool FloodDraining { get; private set; }
    private double floodFlushLeft;

    /// <summary>Puddle from either source, for "the floor is swimming" (0..1).</summary>
    public double Floor => Math.Max(FloorSink, FloorToilet);

    /// <summary>
    /// One flush. Free drain: the bowl is sucked down and refills. Clogged: the cistern water has nowhere to
    /// go and lifts the level to just under the rim (then it seeps away slowly); if the bowl was already
    /// brim-full it spills over onto the floor. Returns true when it spilled.
    /// </summary>
    public bool Flush(bool clogged)
    {
        if (Submerged)
        {
            // nothing visible in the bowl: only a free drain lets some of the flood through while it runs
            if (!clogged) floodFlushLeft = FloodFlushSeconds;
            return false;
        }
        if (!clogged)
        {
            Toilet = FlushEmptied;
            refillDelay = FlushRefillDelay;
            return false;
        }
        if (Toilet >= ToiletBrim)
        {
            Toilet = 1;
            FloorToilet = Math.Min(1, FloorToilet + FlushSpill);
            return true;
        }
        Toilet = Math.Max(Toilet, FlushSurge);
        return false;
    }

    /// <summary>Scooping water out of the room (into the toilet): lowers the room level.</summary>
    public void Bail(double metres) => Room = Math.Max(0, Room - metres);

    public void Step(double dt, WaterInput w)
    {
        StepSink(dt, w);
        StepToilet(dt, w);
        var full = 0;
        if (SinkOverflowing)
        {
            FloorSink = Math.Min(1, FloorSink + FloorPerSecond * dt);
            if (FloorSink >= 1) full++;
        }
        if (ToiletOverflowing)
        {
            FloorToilet = Math.Min(1, FloorToilet + FloorPerSecond * dt);
            if (FloorToilet >= 1) full++;
        }
        if (full > 0) Room = Math.Min(RoomMax, Room + RoomPerSecond * full * dt);

        // flood above the rim and a free drain: water goes down only while the flush runs
        FloodDraining = false;
        if (Submerged && !w.ToiletClogged)
        {
            var rate = floodFlushLeft > 0 ? FloodFlushMetres / FloodFlushSeconds
                     : w.FlushJammed ? FloodJammedPerSecond : 0;
            if (rate > 0)
            {
                FloodDraining = true;
                // below the rim the bowl is separate again: from there only bailing helps
                Room = Math.Max(ToiletRimMetres - 0.002, Room - rate * dt);
            }
        }
        floodFlushLeft = Math.Max(0, floodFlushLeft - dt);
    }

    private void StepSink(double dt, WaterInput w)
    {
        SinkOverflowing = false;
        if (w.SinkBroken)
        {
            // half the basin is gone: nothing stays in it, the tap water runs straight onto the floor
            Sink = 0;
            SinkOverflowing = w.FaucetOn;
            return;
        }
        if (w.FaucetOn && w.SinkClogged)
        {
            Sink = Math.Min(1, Sink + FillPerSecond * dt);
            SinkOverflowing = Sink >= 1;
        }
        else if (w.FaucetOn)
        {
            // the drain keeps up: the level settles at a small pool (drains down if it was higher)
            Sink = Sink < PoolLevel
                ? Math.Min(PoolLevel, Sink + PoolEasePerSecond * dt)
                : Math.Max(PoolLevel, Sink - DrainPerSecond * dt);
        }
        else if (!w.SinkClogged)
        {
            Sink = Math.Max(0, Sink - DrainPerSecond * dt);
        }
        // faucet off + clogged: the water just stands
    }

    private void StepToilet(double dt, WaterInput w)
    {
        ToiletOverflowing = false;
        if (Submerged)
        {
            // under the flood the bowl is simply full; a jammed flush into a clogged bowl still feeds the flood
            Toilet = 1;
            ToiletOverflowing = w.FlushJammed && w.ToiletClogged;
            refillDelay = 0;
            return;
        }
        if (w.FlushJammed && w.ToiletClogged)
        {
            Toilet = Math.Min(1, Toilet + ToiletFillPerSecond * dt);
            ToiletOverflowing = Toilet >= 1;
        }
        else if (w.ToiletClogged)
        {
            Toilet = Toilet > ToiletClogged
                ? Math.Max(ToiletClogged, Toilet - ToiletSinkPerSecond * dt)
                : Math.Min(ToiletClogged, Toilet + ToiletDrainPerSecond * dt);   // re-clogged: back up to the paper
        }
        else if (refillDelay > 0)
        {
            refillDelay -= dt;   // just flushed: the bowl stays empty while the cistern runs
        }
        else if (Toilet < ToiletFree)
        {
            Toilet = Math.Min(ToiletFree, Toilet + ToiletRefillPerSecond * dt);
        }
        else
        {
            // free drain (a jammed flush just keeps rinsing)
            Toilet = Math.Max(ToiletFree, Toilet - ToiletDrainPerSecond * dt);
        }
    }
}
