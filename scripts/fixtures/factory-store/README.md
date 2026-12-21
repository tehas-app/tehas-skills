# The factory leg's fixture store

The three directories a tehas factory host gives its read-only MCP
server, filled with a small, made-up factory, for the factory leg of the
`compat` job (`scripts/compat-factory.sh`):

- `live/`: `health.json` and `status.json`, as the dispatcher's poll
  publishes them;
- `mcp/`: `sessions.jsonl`, the sessions snapshot, one parked work run of
  issue 7;
- `logs/`: `dispatch.log`, the dispatcher's log.

`@NOW@` is replaced with the time of the run before the server starts,
so no answer is stale. The repository `o/r` and the issues are made up.
The server is the core's own release; only its inputs are fixtures.
