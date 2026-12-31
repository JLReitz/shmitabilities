import { describe, expect, vi } from "vitest";
import { formatShmittyContext, inspectShmittyContext } from "../src/context.js";

import { registerPiContextHooks } from "../src/pi-shmitty-system/context.js";
import { test } from "./fixtures/filesystem.js";

interface PiContext
{
    cwd: string;
}

function createPi(): {
    handlers: Map<string, (event: unknown, context: PiContext) => Promise<void>>;
    pi: { on: (event: string, handler: (event: unknown, context: PiContext) => Promise<void>) => void };
}
{
    const handlers = new Map<string, (event: unknown, context: PiContext) => Promise<void>>();
    return {
        handlers,
        pi: {
            on(event, handler): void
            {
                handlers.set(event, handler);
            },
        },
    };
}

describe("registerPiContextHooks", () =>
{
    test("emitsAtStartupAndAfterCompactionAndDirectoryChange", async ({ filesystem }) =>
    {
        const firstDirectory = filesystem.createRepository("one");
        const secondDirectory = filesystem.createRepository("two");
        const { handlers, pi } = createPi();
        const emit = vi.fn();
        const home = await filesystem.createDirectory("home");
        const inspect = async (cwd: string) => formatShmittyContext(await inspectShmittyContext(cwd, home));
        registerPiContextHooks(pi, { inspect, emit, stderr: vi.fn() });

        await handlers.get("session_start")?.({}, { cwd: firstDirectory });
        await handlers.get("before_agent_start")?.({}, { cwd: firstDirectory });
        await handlers.get("before_agent_start")?.({}, { cwd: secondDirectory });
        await handlers.get("session_compact")?.({}, { cwd: secondDirectory });

        expect(emit.mock.calls).toEqual([
            [`Project root: ${firstDirectory}\nThis is the main checkout.`],
            [`Project root: ${secondDirectory}\nThis is the main checkout.`],
            [`Project root: ${secondDirectory}\nThis is the main checkout.`],
        ]);
    });

    test("emitsNoContextWhenInspectionFails", async ({ filesystem }) =>
    {
        const cwd = filesystem.createRepository("one");
        const { handlers, pi } = createPi();
        const emit = vi.fn();
        const stderr = vi.fn();
        const inspect = vi.fn(async () => Promise.reject(new Error("git failed")));
        registerPiContextHooks(pi, { inspect, emit, stderr });

        await handlers.get("session_start")?.({}, { cwd });

        expect(stderr.mock.calls).toEqual([["git failed"]]);
        expect(emit).not.toHaveBeenCalled();
    });
});
