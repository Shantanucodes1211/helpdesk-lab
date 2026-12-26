# Slow computer

1. Ask what changed, and whether it's slow at startup, in one program or all the time.
2. Restart it. *Shut down* on Windows often doesn't fully restart the system.
3. Open Task Manager and sort by CPU, memory and disk to see which one is full.
4. Switch off startup programs nobody needs.
5. Check for free disk space, waiting Windows updates and malware.
6. Check the disk's health. Back up first if it reports errors:

        Get-PhysicalDisk | Select-Object FriendlyName, MediaType, HealthStatus

A constantly running fan points to one busy process, or to blocked vents.
