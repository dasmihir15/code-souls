# Reporting security issues

Please report security issues privately. On the [Security tab](https://github.com/dasmihir15/code-souls/security), choose **Report a vulnerability** when it is available. If that option is missing, open an issue titled **Request for a private security contact** with no technical details. Wait for a private channel before sharing the report.

In private, include the commit you tested, OS and tool versions, a minimal reproduction using synthetic files, and the observed impact. Keep personal repository contents, credentials and private recordings out of reports. Please allow time for investigation and a coordinated fix.

## Local use

- The player is for one person on a trusted machine. Keep it on the loopback interface. Do not expose it through a public tunnel or a shared proxy.
- The compiler parses source without running the input project. It still relies on parsers, the system compiler, Git and FFmpeg. Use trusted builds and keep them up to date.
- Only select folders you intend to analyze. Watch mode reads changes in the selected tree. A Git ignore rule is not a privacy boundary for the source scanner.
- Check MIDI markers, playlists, score metadata and log output before sharing. Paths, names, code tokens and commit information may appear there.

Please test the latest version on `main` when possible. There is no separate long-term support branch.
