# Security Policy

## Supported Versions

Only the latest release receives security fixes.

## Reporting a Vulnerability

Please do not open a public issue. Report it privately via
[GitHub Security Advisories](https://github.com/Ajimaru/pihole-display/security/advisories/new)
and include steps to reproduce and the affected version (shown in the
System screen header).

This is a hobby project maintained in spare time, so there is no fixed
response time. You will get an answer once the report has been looked at.

## Scope

pihole-display runs as root. It reads Pi-hole's local CLI password
(`/etc/pihole/cli_pw`), and its menus restart Pi-hole and Unbound, reboot
the device and shut it down. Report any way for another local user or a
network client to trigger these actions without logging in. Vulnerabilities in Pi-hole or Unbound themselves should be reported
to those projects.
