# Find a network, Wi-Fi or VPN problem

Start at the computer and work outwards. The first step that fails tells you where to look.

1. Run `ipconfig /all`. An address starting with 169.254 means the computer never got one from DHCP.
2. Run `ping 127.0.0.1` to check the computer's own networking.
3. Ping the default gateway to check the local network.
4. Run `ping 1.1.1.1` to check the internet connection.
5. Run `nslookup example.com` to check DNS. If step 4 worked and this doesn't, it's a DNS problem.

## Wi-Fi drops in one room

Compare the signal there with a desk where it works. The access point may be too far away or on a crowded channel. Some laptops also hang on to a distant access point when there's a closer one.

## The VPN connects but shared drives don't open

Try the file server by its IP address. If that works, the VPN isn't giving out the company's DNS server. If it doesn't, look at the route, the firewall and whether the person is in the VPN group.
