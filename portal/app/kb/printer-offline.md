# Printer shows offline

Start by finding out whether it affects one person or everyone.

**Everyone**

1. Check for errors, paper and toner on the printer itself.
2. Print its network page and note the IP address.
3. Ping that address from a computer: `ping 192.168.1.50`
4. No reply points to the cable, the switch port or a changed address. Restart the printer and compare the address with the one the print server uses.
5. If it replies, restart the Print Spooler service on the print server.

**One person**

1. Clear stuck jobs in the print queue.
2. Check that *Use Printer Offline* is switched off.
3. Restart the spooler as administrator:

        net stop spooler
        net start spooler

4. Remove the printer and add it again.
