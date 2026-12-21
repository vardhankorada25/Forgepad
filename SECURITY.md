# Security and reporting

Use trusted repositories and trusted local model servers. Review every diff and keep independent backups. Avoid secrets in files, tasks, tests and output. Filtering is best effort. History and snapshots are plaintext. Separate user accounts should use separate state directories.

The built-in cases evaluator accepts a restricted integer language. The Windows x64 WASI profiles use pinned guest binaries, read-only snapshots, fuel, a wall clock timeout and a 128 MiB guest linear memory limit. Host engine overhead is additional. The test harness shares a guest with the subject, so a passing result can be forged. The engine and local Python installation are trusted. No host fallback occurs for missing WASI runtimes.

The CLI check command, SDK callbacks, model servers and optional external integrations run outside this boundary. Never use them to run unreviewed generated code. Keep third-party APIs disabled for private code unless you have explicitly reviewed everything sent. Treat the Docker profile as experimental.

For security issues, use GitHub private vulnerability reporting if enabled. Otherwise open a minimal issue requesting a private contact channel. Omit sensitive details, credentials and project data.
