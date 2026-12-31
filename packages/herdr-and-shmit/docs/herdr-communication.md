# herdr-communication

Any agent in an hc terminal can exchange messages with another terminal. The skill explains hc
directly. A sender can be a peer, a child or a parent. See [Runtime](dependencies.md#runtime).

## Contents

- [Sending](#sending)
- [Receiving](#receiving)
- [Missing replies](#missing-replies)

## Sending

Check the intended recipient with `hc get t2`. Send the response as a single literal argument.
For example, a child at t14 can answer its parent at t2.

```bash
hc send t2 'The parser accepts empty records. The regression is in parse_row.'
```

The same route carries a blocker and the specific decision needed. Leave the response visible
if delivery fails. For a report over 4 KiB of UTF-8 text, save it to a file and run
`hc put t2 report.txt`. Send the returned path separately. The transfer limit is 8 MiB.
A file transfer alone leaves the recipient unaware of the path.

## Receiving

hc can inject the message directly into t2. A wait can wake before t2 processes that input.

```text
  t14 ── hc send t2 ──► hc ──┬──► t2 input receives the response
                             └──► t2 wait receives sender metadata
```

With sender tags enabled, t2 sees the sender address, terminal name and response together.

```text
<hc from="t14 review">The parser accepts empty records. The regression is in parse_row.</hc>
```

While independent work remains, incoming replies arrive through terminal input without a wait.
When a reply blocks further work, use `hc wait t14` for one terminal. A parent can also use `hc wait --children any` or
`hc wait --children all`. Check the sender on every wake. If another terminal sent the message,
check t14 separately. The hc setting `notes = false` disables tags and parent notices.

For a task with a timing estimate or deadline, `hc wait "$TARGET" --timeout "$INTERVAL"`
waits up to the specified number of seconds. A message or status change can wake the wait
earlier. On timeout, `hc read "$TARGET"` shows progress. Each new wait uses the time until
the next check or deadline, whichever comes first.

## Missing replies

When a turn ends before a report arrives, inspect `hc read t14`. Check the same output on a
blocked, error or exit notice, or when the sender is unclear. Compare visible history with the
requested work before acting on it. A completed turn alone gives no evidence of success.
See [Verify](../README.md#verify).
