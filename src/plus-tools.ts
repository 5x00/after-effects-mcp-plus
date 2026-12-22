// plus-tools.ts
// After Effects MCP Plus: tools added on top of DaxPerera/after-effects-mcp for editing footage
// (import, place and trim clips, nest comps, styled text, effects, frames for review, render queue, save).
//
// Unlike the original tools, which queue a command and leave you to call get-results, each tool here
// waits for the bridge panel's answer and returns it, matched by a request id.

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import { randomUUID } from "crypto";
import { z } from "zod";

export const PLUS_COMMANDS = [
  "importFiles", "listProjectItems", "moveItemsToFolder", "createComp", "placeClip", "setLayerTiming",
  "precomposeLayers", "reorderLayer", "getCompInfo", "setPropertyValue", "addEffect", "createStyledText", "findFonts",
  "saveFrame", "addToRenderQueue", "saveProject", "batch"
];

function bridgeDir(): string {
  const dir = path.join(os.homedir(), "Documents", "ae-mcp-bridge");
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  return dir;
}

// Several tools can be called at once; the bridge has one command file, so calls take turns.
let queue: Promise<unknown> = Promise.resolve();

/** JSON with every non-ASCII character escaped as \\uXXXX. ExtendScript reads files in the system code page
 * unless told otherwise, which turns UTF-8 text such as "·" or "→" into mojibake; an all-ASCII file reads the
 * same in any encoding. */
export function asciiJson(data: unknown): string {
  return JSON.stringify(data, null, 2).replace(/[\u007f-\uffff]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
}

export function runBridgeCommand(command: string, args: Record<string, unknown>, timeoutMs = 30000): Promise<string> {
  const job = queue.then(() => runOnce(command, args, timeoutMs));
  queue = job.catch(() => undefined);
  return job;
}

async function runOnce(command: string, args: Record<string, unknown>, timeoutMs: number): Promise<string> {
  const dir = bridgeDir();
  const resultPath = path.join(dir, "ae_mcp_result.json");
  const commandPath = path.join(dir, "ae_command.json");
  const requestId = randomUUID();
  fs.writeFileSync(resultPath, JSON.stringify({ status: "waiting", requestId, timestamp: new Date().toISOString() }));
  fs.writeFileSync(commandPath, asciiJson({ command, args, requestId, timestamp: new Date().toISOString(), status: "pending" }));

  const start = Date.now();
  let picked = false;
  while (Date.now() - start < timeoutMs) {
    await new Promise(r => setTimeout(r, 150));
    try {
      const raw = fs.readFileSync(resultPath, "utf8");
      const parsed = JSON.parse(raw);
      // only the answer to this request counts; anything else is stale or another call's
      if (parsed._requestId === requestId) return raw;
    } catch { /* file mid-write; keep polling */ }
    if (!picked) {
      try { picked = JSON.parse(fs.readFileSync(commandPath, "utf8")).status !== "pending"; } catch { /* ignore */ }
    }
  }
  return JSON.stringify({
    status: "error",
    message: picked
      ? `After Effects took the '${command}' command but did not answer within ${timeoutMs / 1000}s. It may still be working (big imports, modal dialogs). Check AE, then call getCompInfo or listProjectItems to see the state.`
      : `After Effects did not pick up the '${command}' command. Open Window > mcp-bridge-auto.jsx in After Effects, tick "Auto-run commands", and make sure no modal dialog is open. If the panel is the original (titled "MCP Bridge Auto" without "(Plus)"), install this version's panel.`
  });
}

function reply(raw: string) {
  let isError = false;
  try {
    const p = JSON.parse(raw);
    isError = p.status === "error" || p.success === false || !!p.error;
  } catch { /* plain text */ }
  return { content: [{ type: "text" as const, text: raw }], isError };
}

const compRef = {
  compName: z.string().optional().describe("Composition name (exact). Omit to use the active comp."),
  compId: z.number().int().optional().describe("Composition item id (from createComp / listProjectItems). Wins over compName.")
};
const layerRef = {
  layerIndex: z.number().int().positive().optional().describe("1-based layer index (1 = top)."),
  layerName: z.string().optional().describe("Layer name, used when layerIndex is not given.")
};
const color = z.union([z.array(z.number()).min(3).max(4), z.string()]).describe("[r,g,b] 0-1, [r,g,b] 0-255, or \"#RRGGBB\"");
const timeout = z.number().int().positive().optional().describe("Milliseconds to wait for After Effects (default 30000).");

export function registerPlusTools(server: McpServer) {
  server.tool(
    "import-files",
    "Import footage, image, audio or image-sequence files into the open After Effects project. Files already in the project are reused (unless reuseExisting is false). Returns item ids, sizes, durations and frame rates.",
    {
      paths: z.array(z.string()).min(1).describe("Absolute file paths on this computer."),
      folderName: z.string().optional().describe("Project panel folder to put them in (created if missing)."),
      sequence: z.boolean().optional().describe("Import each path as the first frame of a numbered image sequence."),
      reuseExisting: z.boolean().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("importFiles", args, timeoutMs ?? 120000))
  );

  server.tool(
    "list-project-items",
    "List project items (footage, stills, comps, folders, solids) with ids, sizes, durations and file paths.",
    {
      type: z.enum(["all", "footage", "still", "comp", "folder", "solid"]).optional(),
      nameContains: z.string().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("listProjectItems", args, timeoutMs))
  );

  server.tool(
    "move-items-to-folder",
    "Move project items (by id or by name) into a project panel folder (created if missing).",
    { itemIds: z.array(z.number().int()).optional(), itemNames: z.array(z.string()).optional(), folderName: z.string(), timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("moveItemsToFolder", args, timeoutMs))
  );

  server.tool(
    "create-comp",
    "Create a composition and return its id. Optionally file it in a project folder.",
    {
      name: z.string(),
      width: z.number().int().positive(),
      height: z.number().int().positive(),
      frameRate: z.number().positive().optional().describe("Default 30."),
      duration: z.number().positive().optional().describe("Seconds, default 10."),
      pixelAspect: z.number().positive().optional(),
      backgroundColor: color.optional(),
      folderName: z.string().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("createComp", args, timeoutMs))
  );

  server.tool(
    "place-clip",
    "Add a footage, still or comp item to a comp as a trimmed clip: source time `sourceIn` lands at comp time `startTime` and plays for `duration` seconds (at `speed`). fit 'cover' fills the frame and shifts toward focusX/focusY (0-1 across the source) so the subject stays in a crop; 'contain' letterboxes; 'none' keeps 100%. Audio is off unless audio is true. New layers go on top.",
    {
      ...compRef,
      itemId: z.number().int().optional().describe("Project item id (from import-files)."),
      itemName: z.string().optional().describe("Project item name, when itemId is not given."),
      startTime: z.number().describe("Comp time where the clip starts, seconds."),
      sourceIn: z.number().optional().describe("Source time to start from, seconds (default 0)."),
      duration: z.number().positive().optional().describe("Seconds on the timeline (default: rest of the source)."),
      speed: z.number().positive().optional().describe("Playback speed, 1 = normal, 0.5 = half speed (time stretch)."),
      fit: z.enum(["cover", "contain", "none"]).optional(),
      focusX: z.number().min(0).max(1).optional(),
      focusY: z.number().min(0).max(1).optional(),
      scale: z.array(z.number()).min(2).max(3).optional().describe("Explicit scale % [x,y]; overrides fit."),
      position: z.array(z.number()).min(2).max(3).optional().describe("Explicit position in comp pixels; overrides fit."),
      layerName: z.string().optional(),
      audio: z.boolean().optional(),
      opacity: z.number().min(0).max(100).optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("placeClip", args, timeoutMs))
  );

  server.tool(
    "set-layer-timing",
    "Change a layer's startTime (where source time 0 sits), inPoint, outPoint or stretch (percent; 200 = half speed).",
    {
      ...compRef, ...layerRef,
      startTime: z.number().optional(), inPoint: z.number().optional(), outPoint: z.number().optional(),
      stretch: z.number().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("setLayerTiming", args, timeoutMs))
  );

  server.tool(
    "precompose-layers",
    "Precompose layers of a comp into a new comp (nesting). Returns the new comp's id.",
    {
      ...compRef,
      layerIndices: z.array(z.number().int().positive()).min(1),
      newCompName: z.string(),
      moveAllAttributes: z.boolean().optional().describe("Default true."),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("precomposeLayers", args, timeoutMs))
  );

  server.tool(
    "reorder-layer",
    "Move a layer in the stack: to an index (1 = top), or directly below / above another layer by name.",
    { ...compRef, ...layerRef, toIndex: z.number().int().positive().optional(), below: z.string().optional(), above: z.string().optional(), timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("reorderLayer", args, timeoutMs))
  );

  server.tool(
    "get-comp-info",
    "Describe a comp: size, fps, duration, and every layer with type, source, in/out points, stretch, effects and text.",
    { ...compRef, timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("getCompInfo", args, timeoutMs))
  );

  server.tool(
    "set-property",
    "Set any layer property by path, as a static value, keyframes (with ease: linear | easeIn | easeOut | easeInOut | hold) or an expression. Paths are '>'-separated display or match names, e.g. 'Transform>Opacity', 'Transform>Scale', 'Effects>Gaussian Blur>Blurriness', 'ADBE Transform Group>ADBE Position'. An unknown segment returns the available children.",
    {
      ...compRef, ...layerRef,
      propertyPath: z.union([z.string(), z.array(z.string())]),
      value: z.unknown().optional(),
      keyframes: z.array(z.object({
        time: z.number(),
        value: z.unknown(),
        ease: z.enum(["linear", "easeIn", "easeOut", "easeInOut", "hold"]).optional()
      })).optional(),
      ease: z.enum(["linear", "easeIn", "easeOut", "easeInOut", "hold"]).optional().describe("Default ease for keyframes without one."),
      expression: z.string().optional().describe("Expression text; \"\" removes it."),
      clearKeyframes: z.boolean().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("setPropertyValue", args, timeoutMs))
  );

  server.tool(
    "add-effect",
    "Add an effect by match name (preferred, e.g. 'ADBE Gaussian Blur 2', 'ADBE Fill', 'ADBE Linear Wipe', 'ADBE Ramp', 'ADBE Drop Shadow') or display name, with optional settings by property name. Returns the effect's property names so they can be keyframed with set-property.",
    {
      ...compRef, ...layerRef,
      matchName: z.string().optional(),
      effectName: z.string().optional(),
      settings: z.record(z.string(), z.unknown()).optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("addEffect", args, timeoutMs))
  );

  server.tool(
    "create-styled-text",
    "Create one text layer from runs that can each have their own font (PostScript name, see find-fonts), size, colour and tracking, e.g. a sans headline with one italic serif word. Per-run styling needs After Effects 24.3+. box gives paragraph text that wraps. Returns the layer's bounds in comp pixels.",
    {
      ...compRef,
      runs: z.array(z.object({
        text: z.string(),
        font: z.string().optional(),
        size: z.number().positive().optional(),
        color: color.optional(),
        tracking: z.number().optional().describe("AE tracking units (1/1000 em)."),
        fauxBold: z.boolean().optional(),
        fauxItalic: z.boolean().optional()
      })).min(1),
      position: z.array(z.number()).length(2),
      box: z.array(z.number()).length(2).optional().describe("[width, height] for wrapping paragraph text."),
      justification: z.enum(["left", "center", "right"]).optional(),
      leading: z.number().optional(),
      anchor: z.enum(["baseline", "top-left", "top-center", "top-right", "center-left", "center", "center-right", "bottom-left", "bottom-center", "bottom-right"]).optional().describe("Which point of the text's box sits at `position` (default: first line's baseline)."),
      startTime: z.number().optional(),
      duration: z.number().positive().optional(),
      layerName: z.string().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("createStyledText", args, timeoutMs))
  );

  server.tool(
    "find-fonts",
    "Search installed fonts (After Effects 24+) and return family, style and the PostScript name text layers need.",
    { query: z.string(), timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("findFonts", args, timeoutMs))
  );

  server.tool(
    "save-frame",
    "Save one frame of a comp as a PNG on this computer, for checking a layout or a cut.",
    { ...compRef, time: z.number(), path: z.string().describe("Absolute .png path."), timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("saveFrame", args, timeoutMs ?? 60000))
  );

  server.tool(
    "add-to-render-queue",
    "Queue a comp in the Render Queue with an output path and optional templates. It only queues; rendering is left to the user.",
    {
      ...compRef,
      outputPath: z.string().optional(),
      outputModuleTemplate: z.string().optional().describe("e.g. 'H.264 - Match Render Settings - 15 Mbps' (AE 2023+); on failure the available names are returned."),
      renderSettingsTemplate: z.string().optional(),
      replace: z.boolean().optional().describe("Remove this comp's earlier unrendered queue items first, so a rebuild doesn't leave duplicates."),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("addToRenderQueue", args, timeoutMs))
  );

  server.tool(
    "save-project",
    "Save the open project, or save it to a new .aep path.",
    { path: z.string().optional(), timeoutMs: timeout },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("saveProject", args, timeoutMs ?? 120000))
  );

  server.tool(
    "batch",
    "Run several bridge commands in one round trip and one undo step. Each step is {command, args} where command is a bridge command name (importFiles, createComp, placeClip, setLayerTiming, precomposeLayers, reorderLayer, getCompInfo, setPropertyValue, addEffect, createStyledText, saveFrame, addToRenderQueue, saveProject, moveItemsToFolder, listProjectItems, findFonts, or an original command such as createShapeLayer or createSolidLayer) and args are that command's arguments. Stops at the first error unless stopOnError is false.",
    {
      steps: z.array(z.object({ command: z.string(), args: z.record(z.string(), z.unknown()).optional() })).min(1),
      stopOnError: z.boolean().optional(),
      undoName: z.string().optional(),
      timeoutMs: timeout
    },
    async ({ timeoutMs, ...args }) => reply(await runBridgeCommand("batch", args, timeoutMs ?? 180000))
  );
}
