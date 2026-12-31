# shmitty-base

This [Shmitabilities](../../README.md) package provides shared development, writing, and skill design practices.

## Contents

- [Build](#build)
- [Verify](#verify)
- [Install](#install)
- [Design](docs/index.md)

## Build

The client reads Markdown directly. No compilation is needed.

## Verify

Run `npm pack --dry-run` here and check that each skill includes its instructions and references.

## Install

From this directory, choose the command for your client. Register the [checkout marketplace](../../README.md#install) first for Codex or Claude Code.

```bash
pi install --local "$PWD"
dsh plugin --profile <profile> add "$PWD"
codex plugin add shmitty-base@shmitabilities
claude plugin install shmitty-base@shmitabilities
```

Check the skill list in a fresh session.
