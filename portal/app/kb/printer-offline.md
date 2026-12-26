# Printer shows offline

First question: is it just you, or everyone?

## Everyone

Go and look at the printer. Check for an error, a paper jam or an empty tray. If it looks fine, print its network page to get the IP address and ping it from a computer:

    ping 192.168.1.50

If there's no answer, check the cable and the switch port. The printer may also have picked up a new address, so compare it with the one the print server uses.

If it does answer, restart the Print Spooler service on the print server.

## One person

Clear any stuck jobs and make sure *Use Printer Offline* isn't ticked. Then restart the spooler from an administrator command prompt:

    net stop spooler
    net start spooler

If that doesn't do it, remove the printer and add it again.
