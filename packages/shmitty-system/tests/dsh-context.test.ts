import type { Context } from "@deepseek-ai/cordis";
import { writeFile } from "node:fs/promises";
import path from "node:path";
import { describe, expect, vi } from "vitest";
import { formatShmittyContext, inspectShmittyContext } from "../src/context.js";

import { registerDshContextHooks } from "../src/dsh/context.js";
import { test } from "./fixtures/filesystem.js";

interface Session
{
    id: string;
}

interface PromptContext
{
    agent?: { session: Session };
}

interface PromptContextProvider
{
    text(context: PromptContext): string;
}

function createDshContext(): {
    contextProvider: { current?: PromptContextProvider };
    ctx: Context;
    handlers: Map<string, (...payload: unknown[]) => Promise<unknown>>;
    setWorkingDirectory(session: Session, cwd: string): void;
}
{
    const handlers = new Map<string, (...payload: unknown[]) => Promise<unknown>>();
    const contextProvider: { current?: PromptContextProvider } = {};
    const workingDirectories = new WeakMap<Session, string>();
    const ctx = {
        on(event: string, handler: (...payload: unknown[]) => Promise<unknown>): void
        {
            handlers.set(event, handler);
        },
        systemPrompt: {
            context(provider: PromptContextProvider): void
            {
                contextProvider.current = provider;
            },
            getContextOrder(): number
            {
                return 100;
            },
        },
        workingDirectory: {
            get(session: Session): string
            {
                const cwd = workingDirectories.get(session);
                if (cwd === undefined)
                {
                    throw new Error("test session has no working directory");
                }
                return cwd;
            },
        },
    } as unknown as Context;

    return {
        contextProvider,
        ctx,
        handlers,
        setWorkingDirectory(session, cwd): void
        {
            workingDirectories.set(session, cwd);
        },
    };
}

describe("registerDshContextHooks", () =>
{
    test("refreshesContextForSessionCompactionAndDirectoryChangeEvents", async ({ filesystem }) =>
    {
        const firstDirectory = filesystem.createRepository("one");
        const secondDirectory = filesystem.createRepository("two");
        const session = { id: "session-a" };
        const { contextProvider, ctx, handlers, setWorkingDirectory } = createDshContext();
        const home = await filesystem.createDirectory("home");
        const inspect = async (cwd: string) => formatShmittyContext(await inspectShmittyContext(cwd, home));
        setWorkingDirectory(session, firstDirectory);
        registerDshContextHooks(ctx, { inspect, stderr: vi.fn() });

        await handlers.get("session/created")?.(session);
        const startup = contextProvider.current?.text({ agent: { session } });
        await filesystem.createDirectory("home", ".agents", "workspaces");
        await filesystem.createSymlink(firstDirectory, "home", ".agents", "workspaces", "one");
        await handlers.get("session/event")?.(session, { type: "compaction/end" });
        const compacted = contextProvider.current?.text({ agent: { session } });
        setWorkingDirectory(session, secondDirectory);
        await handlers.get("session/event")?.(session, { type: "working-directory/change" });
        const output = contextProvider.current?.text({ agent: { session } });

        expect(startup).toBe(`Project root: ${firstDirectory}\nThis is the main checkout.`);
        expect(compacted).toBe([
            `Workspace root: ${firstDirectory}`,
            `Find workspace task documents at ${firstDirectory}/.agents/tasks.`,
            "",
            `Project root: ${firstDirectory}`,
            "This is the main checkout.",
        ].join("\n"));
        expect(output).toBe(`Project root: ${secondDirectory}\nThis is the main checkout.`);
    });

    test("suppliesEmptyContextWhenInspectionFails", async ({ filesystem }) =>
    {
        const cwd = filesystem.createRepository("one");
        const session = { id: "session-a" };
        const { contextProvider, ctx, handlers, setWorkingDirectory } = createDshContext();
        const stderr = vi.fn();
        const inspect = vi.fn(async () => Promise.reject(new Error("registry unreadable")));
        setWorkingDirectory(session, cwd);
        registerDshContextHooks(ctx, { inspect, stderr });

        await handlers.get("session/created")?.(session);
        const output = contextProvider.current?.text({ agent: { session } });

        expect(output).toBe("");
        expect(stderr.mock.calls).toEqual([["registry unreadable"]]);
    });

    test("suppliesLiteralWorkspaceOnlyAndWorktreeOnlyGuidance", async ({ filesystem }) =>
    {
        const home = await filesystem.createDirectory("home");
        const workspace = await filesystem.createDirectory("workspace");
        const workspaceCwd = await filesystem.createDirectory("workspace", "project");
        await filesystem.createDirectory("home", ".agents", "workspaces");
        await filesystem.createSymlink(workspace, "home", ".agents", "workspaces", "workspace");
        const repository = filesystem.createRepository("repository");
        const worktree = filesystem.createWorktree(repository, "linked-worktree");
        const workspaceSession = { id: "workspace-session" };
        const worktreeSession = { id: "worktree-session" };
        const { contextProvider, ctx, handlers, setWorkingDirectory } = createDshContext();
        const inspect = async (cwd: string) => formatShmittyContext(await inspectShmittyContext(cwd, home));
        setWorkingDirectory(workspaceSession, workspaceCwd);
        setWorkingDirectory(worktreeSession, worktree);
        registerDshContextHooks(ctx, { inspect, stderr: vi.fn() });

        await handlers.get("session/created")?.(workspaceSession);
        const workspaceOutput = contextProvider.current?.text({ agent: { session: workspaceSession } });
        await handlers.get("session/created")?.(worktreeSession);
        const worktreeOutput = contextProvider.current?.text({ agent: { session: worktreeSession } });

        expect(workspaceOutput).toBe([
            `Workspace root: ${workspace}`,
            `Find workspace task documents at ${workspace}/.agents/tasks.`,
        ].join("\n"));
        expect(worktreeOutput).toBe([
            `Project root: ${worktree}`,
            "This is a linked worktree.",
            "Use the `shmitty-version-control` skill for work in this project.",
        ].join("\n"));
    });

    test("suppliesEmptyContextWhenExistingRegistryCannotBeEnumerated", async ({ filesystem }) =>
    {
        const cwd = filesystem.createRepository("project");
        const home = await filesystem.createDirectory("home");
        const session = { id: "session-a" };
        const { contextProvider, ctx, handlers, setWorkingDirectory } = createDshContext();
        const stderr = vi.fn();
        const inspect = async (cwd: string) => formatShmittyContext(await inspectShmittyContext(cwd, home));
        await filesystem.createDirectory("home", ".agents");
        await writeFile(path.join(home, ".agents", "workspaces"), "not a directory");
        setWorkingDirectory(session, cwd);
        registerDshContextHooks(ctx, { inspect, stderr });

        await handlers.get("session/created")?.(session);
        const output = contextProvider.current?.text({ agent: { session } });

        expect(output).toBe("");
        expect(stderr).toHaveBeenCalledOnce();
        expect(stderr.mock.calls[0]?.[0]).toEqual(expect.any(String));
        expect(stderr.mock.calls[0]?.[0]).not.toBe("");
    });
});
