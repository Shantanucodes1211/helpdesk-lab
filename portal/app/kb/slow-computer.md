# Slow computer

Ask when it's slow. Slow at startup, slow in one program and slow all day are three different problems. Ask what changed recently as well.

Then restart it. Shutting down often isn't the same thing, because Windows keeps part of the system saved for a faster start.

If it's still slow, open Task Manager and sort by CPU, memory and disk to see which one is maxed out. Turn off startup programs nobody uses. Check for a full disk, updates waiting to install and malware.

It's also worth checking the health of the disk. If this reports a problem, back up before you do anything else:

    Get-PhysicalDisk | Select-Object FriendlyName, MediaType, HealthStatus

A fan that never stops means something is keeping the computer busy, or the vents are full of dust.
