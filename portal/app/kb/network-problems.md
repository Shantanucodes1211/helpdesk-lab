# Find a network, Wi-Fi or VPN problem

Work outwards and stop at the first step that fails.

1. `ipconfig /all` shows the address. One starting with 169.254 means the computer got none from DHCP.
2. `ping 127.0.0.1` tests the computer itself.
3. Ping the default gateway to test the local network.
4. `ping 1.1.1.1` tests the internet connection.
5. `nslookup example.com` tests DNS. If step 4 works and this fails, the problem is name lookup.

**Wi-Fi drops in one room:** compare signal strength there and at a desk that works. Look for a distant access point, a crowded channel or a device that clings to a far one.

**VPN connects but shared drives don't open:** try the server by IP address. If that works, the VPN isn't handing out the company's DNS server. If it doesn't, check the route, the firewall and the person's VPN group.
