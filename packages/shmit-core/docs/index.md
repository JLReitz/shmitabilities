# Shared settings

`@jlreitz/shmit-core` supplies account paths and reads shared TOML settings for capability packages.
Each capability interprets the settings that it uses.

## Contents

- [Entry points](#entry-points)
- [Settings flow](#settings-flow)
- [Dependencies and validation](#dependencies-and-validation)

## Entry points

```ts
import {
  locateManagedAgentRoot,
  locateSharedSettingsRoot,
  readSharedSettings,
} from '@jlreitz/shmit-core';
```

`locateManagedAgentRoot()` returns `${HOME}/.agents` for the current account.
`locateSharedSettingsRoot()` returns `${HOME}/.config/shmit`. `readSharedSettings(settingsRoot?)`
reads `settings.toml` from the selected directory and returns `Promise<SharedSettings>`, where
`SharedSettings` is `Record<string, unknown>`.

## Settings flow

The account supplies the settings file. The reader supplies parsed values to the capability. The
capability validates its keys and applies its defaults.

```text
┌────────────────┐                   ┌────────────┐
│ Account config │ ─ settings.toml ► │ shmit-core │
└────────────────┘                   └────────────┘

┌────────────┐                   ┌────────────┐
│ shmit-core │ ─ parsed values ► │ Capability │
└────────────┘                   └────────────┘

┌────────────┐                           ┌───────────────────────┐
│ shmit-core │ ─ read or parse failure ► │ Caller receives error │
└────────────┘                           └───────────────────────┘
```

Each call reads the file and follows filesystem symbolic links. An absent file or directory produces
an empty object. Other read errors and TOML parse errors reach the caller. The caller can pass
another settings directory as the optional argument.

## Dependencies and validation

The runtime uses Node.js and `smol-toml`. TypeScript emits JavaScript and declarations under
`dist/`. The package exposes the compiled entry through its root export. See [Other shared
packages](../../../docs/dependencies.md#other-shared-packages) for installation and verification.
The [shmit-core](../README.md) README gives build and test commands.
