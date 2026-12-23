# 🎬 After Effects MCP Plus

> **A modified version of [DaxPerera/after-effects-mcp](https://github.com/DaxPerera/after-effects-mcp)** (MIT) with footage-editing capabilities added: importing media, placing and trimming clips on a timeline, nesting comps, styled text, effects by property path, frame grabs for review, render-queue setup and saving the project. Everything the original does still works the same way; the additions are listed in [What's added in Plus](#-whats-added-in-plus).

✨ A Model Context Protocol (MCP) server for Adobe After Effects that lets AI assistants (Claude, Cursor and others) build and edit After Effects projects through a small panel running inside AE.

## ➕ What's added in Plus

The original server can create comps, text, shapes, solids and cameras and animate their properties, but it can't bring footage into a project or cut it. Plus adds the editing half:

| Tool | What it does |
|---|---|
| `import-files` | Import videos, stills, audio or image sequences into the project (optionally into a folder); reuses items already imported |
| `list-project-items` | List footage, stills, comps, folders and solids with ids, sizes, durations, frame rates and file paths |
| `move-items-to-folder` | Organise the project panel |
| `create-comp` | Create a comp and get its id back, optionally inside a folder |
| `place-clip` | Put a footage/still/comp item on a comp's timeline as a trimmed clip: source in-point, timeline start, duration, speed (time stretch), and fit (`cover` with a focus point to keep the subject in a crop, `contain`, `none`) |
| `set-layer-timing` | Change a layer's start time, in/out points or stretch |
| `reorder-layer` | Move a layer to an index, or directly above/below another layer |
| `precompose-layers` | Nest layers into a new comp (e.g. one comp per shot or per slide) |
| `get-comp-info` | Read back a comp: every layer's type, source, in/out, stretch, effects and text |
| `set-property` | Set any property by path (`Transform>Opacity`, `Effects>Gaussian Blur>Blurriness`, match names too) as a value, eased keyframes or an expression |
| `add-effect` | Add an effect by match name or display name with settings; returns its property names for keyframing |
| `create-styled-text` | One text layer from several styled runs (e.g. a sans headline with one italic serif word in an accent colour; needs AE 24.3+ for per-run styles), point or paragraph text, anchored by any corner, edge or centre of its box, returns the text's bounds |
| `find-fonts` | Search installed fonts and get the PostScript names text layers need (AE 24+) |
| `save-frame` | Save a frame of a comp as PNG, so the assistant can check a layout or a cut |
| `add-to-render-queue` | Queue a comp with an output path and templates, and list the output-module templates this AE has. It only queues: you press Render |
| `save-project` | Save, or save as a new `.aep` |
| `batch` | Run many commands in one round trip and one undo step |

Other changes:

- **The new tools wait for After Effects and return its answer**, matched by a request id, instead of queuing and asking you to call `get-results`. Calls made at the same time take turns. If AE doesn't respond, the error says whether the panel never picked the command up (panel closed, auto-run off, a dialog open) or picked it up and is still busy.
- The bridge panel polls every 0.5 s instead of 2 s, and is titled **MCP Bridge Auto (Plus)**.
- All the new commands are also accepted by `run-script`.
- The original tools are unchanged.

### Example: cut a 9:16 reel from a 16:9 export

```
import-files     paths: ["E:/Work/Project/Exports/Final/India.mp4"], folderName: "Footage"      -> itemId 12
create-comp      name: "Reel 9x16", width: 1080, height: 1920, frameRate: 25, duration: 18     -> compId 15
place-clip       compId: 15, itemId: 12, sourceIn: 6.0, startTime: 0,   duration: 2.6, focusX: 0.45
place-clip       compId: 15, itemId: 12, sourceIn: 9.1, startTime: 2.6, duration: 2.4, speed: 0.8
set-property     compId: 15, layerIndex: 1, propertyPath: "Transform>Opacity", keyframes: [{time: 2.6, value: 0}, {time: 3.0, value: 100, ease: "easeOut"}]
create-styled-text compId: 15, runs: [{text: "One blockout. ", font: "DMSans-Bold", size: 84}, {text: "Three markets.", font: "PlayfairDisplay-Italic", size: 84, color: "#2563EB"}], position: [540, 1500], justification: "center"
save-frame       compId: 15, time: 1.0, path: "E:/Work/Project/_review/reel_t1.png"
save-project     path: "E:/Work/Project/Social.aep"
```

## 🔌 Install as a Claude plugin (recommended)

This repository is also a Claude plugin and its own plugin marketplace. Installing it starts the MCP server for you (no config file to edit), and adds the **work-showcase-social** skill, which turns a folder of project footage into an on-brand Instagram Reel, Instagram carousel and LinkedIn post built in After Effects. Its scripts measure shots, motion, speech and music (PySceneDetect, optical flow, librosa, Whisper), Claude reviews frame strips and logs cut points and AI morphing, and a cut checker makes sure every cut has a reason before anything is built.

It also adds the **ad-versioning** skill, which cuts one master ad into a matrix of performance-marketing versions: 6 s bumpers, 10–15 s and 20–30 s cut-downs and a full-length re-cut, with different hooks and message orders, every placement (9:16, 4:5, 1:1, 16:9), word-synced captions from Whisper and CTA end cards, each built in After Effects and named for the ads manager. Run `python3 skills/ad-versioning/scripts/setup_speech.py` once to install Whisper (faster-whisper) and its model.

You need **Node.js 18+** on your PATH (the server ships prebuilt in `dist/`, so there's nothing to `npm install`).

**Claude app (desktop):** open the Plugins page, choose **Add > Add marketplace**, enter `5x00/after-effects-mcp-plus` (or `https://github.com/5x00/after-effects-mcp-plus`), then install **After Effects MCP Plus** from it.

**Claude Code:**

```
/plugin install after-effects-mcp-plus --marketplace 5x00/after-effects-mcp-plus
```

or, on older versions, `/plugin marketplace add 5x00/after-effects-mcp-plus` followed by `/plugin install after-effects-mcp-plus@after-effects-mcp-plus`.

**Then, once, in After Effects** (a plugin can't write into After Effects' program folder):

1. Copy [`dist/scripts/mcp-bridge-auto.jsx`](dist/scripts/mcp-bridge-auto.jsx) into `C:\Program Files\Adobe\Adobe After Effects <version>\Support Files\Scripts\ScriptUI Panels\` (Windows) or `/Applications/Adobe After Effects <version>/Scripts/ScriptUI Panels/` (macOS). Copying there needs admin rights. Or, from a clone of this repo, run `node install-bridge.js` in a terminal opened as Administrator.
2. **Edit > Preferences > Scripting & Expressions**: tick **Allow Scripts to Write Files and Access Network**.
3. Restart After Effects, open **Window > mcp-bridge-auto.jsx** ("MCP Bridge Auto (Plus)") and keep **Auto-run commands** ticked while you work.

Updating the plugin updates the server and the skill. If the panel script changed in a release, copy it again.

## Table of Contents
- [What's added in Plus](#-whats-added-in-plus)
- [Install as a Claude plugin](#-install-as-a-claude-plugin-recommended)
- [Features](#features)
  - [Core Composition Features](#core-composition-features)
  - [Layer Management](#layer-management)
  - [Animation Capabilities](#animation-capabilities)
- [Setup Instructions](#setup-instructions)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Update MCP Config](#Update-MCP-Config)
  - [Running the Server](#running-the-server)
- [Usage Guide](#usage-guide)
  - [Creating Compositions](#creating-compositions)
  - [Working with Layers](#working-with-layers)
  - [Animation](#animation)
- [Available MCP Tools](#available-mcp-tools)
- [For Developers](#for-developers)
  - [Project Structure](#project-structure)
  - [Building the Project](#building-the-project)
  - [Contributing](#contributing)
- [License](#license)

## 📦 Features

The original server's features, all still available:

### 🎥 Core Composition Features
- **Create compositions** with custom settings (size, frame rate, duration, background color)
- **List all compositions** in a project
- **Get project information** such as frame rate, dimensions, and duration

### 🧱 Layer Management
- **Create text layers** with customizable properties (font, size, color, position)
- **Create shape layers** (rectangle, ellipse, polygon, star) with colors and strokes
- **Create solid/adjustment layers** for backgrounds and effects
- **Create camera layers** with configurable zoom and position
- **Create null objects** for animation control
- **Modify layer properties** like position, scale, rotation, opacity, timing
- **Toggle 2D/3D mode** for layers
- **Set blend modes** (normal, multiply, screen, etc.)
- **Track matte** support (alpha, luma, inverted)
- **Duplicate layers** with optional rename
- **Delete layers** from composition
- **Create/modify masks** with feather, expansion, and opacity

### 🌀 Animation Capabilities
- **Set keyframes** for layer properties (Position, Scale, Rotation, Opacity, etc.)
- **Apply expressions** to layer properties for dynamic animations
- **Batch set properties** across multiple layers at once

## ⚙️ Setup Instructions

### 🛠 Prerequisites
- Adobe After Effects (2022 or later)
- Node.js (v14 or later)
- npm or yarn package manager

### 📥 Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/5x00/after-effects-mcp-plus.git
   cd after-effects-mcp-plus
   ```

2. **Install dependencies**
   ```bash
   npm install
   # or
   yarn install
   ```

3. **Build the project**
   ```bash
   npm run build
   # or
   yarn build
   ```

4. **Install the After Effects panel**
   ```bash
   npm run install-bridge
   # or
   yarn install-bridge
   ```
   This will copy the necessary scripts to your After Effects installation. On Windows run it from a terminal opened as Administrator, because it writes into `Program Files`. If it can't, copy `build/scripts/mcp-bridge-auto.jsx` by hand into `C:\Program Files\Adobe\Adobe After Effects <version>\Support Files\Scripts\ScriptUI Panels\`.

5. **Let scripts write files**: in After Effects, Edit > Preferences > Scripting & Expressions, tick **Allow Scripts to Write Files and Access Network**. The panel talks to the server through files in `Documents/ae-mcp-bridge`.

### 🔧 Update MCP Config

#### Option 1: Using .mcp.json (Recommended for Claude Code)
The repository includes a `.mcp.json` file for easy configuration. Copy or reference it in your MCP settings:

```json
{
  "mcpServers": {
    "AfterEffectsMCP": {
      "command": "node",
      "args": ["PATH/TO/after-effects-mcp-plus/build/index.js"]
    }
  }
}
```

#### Option 2: Manual Configuration
Go to your client (e.g., Claude or Cursor) and update your config file:

```json
{
  "mcpServers": {
    "AfterEffectsMCP": {
      "command": "node",
      "args": ["C:\\Users\\YOU\\after-effects-mcp-plus\\build\\index.js"]
    }
  }
}
```

### ▶️ Running the Server

1. **Start the MCP server.** MCP clients such as the Claude desktop app start it for you from the config above; run `npm start` only to try it by hand.

2. **Open After Effects**

3. **Open the MCP Bridge Auto panel**
   - In After Effects, go to Window > mcp-bridge-auto.jsx
   - The panel will automatically check for commands every few seconds
   - Make sure the "Auto-run commands" checkbox is enabled

## 🚀 Usage Guide

Once you have the server running and the MCP Bridge panel open in After Effects, you can control After Effects through the MCP protocol. This allows AI assistants or custom applications to send commands to After Effects.

### 📘 Creating Compositions

You can create new compositions with custom settings:
- Name
- Width and height (in pixels)
- Frame rate
- Duration
- Background color

Example MCP tool usage (for developers):
```javascript
mcp_aftereffects_create_composition({
  name: "My Composition", 
  width: 1920, 
  height: 1080, 
  frameRate: 30,
  duration: 10
});
```

### ✍️ Working with Layers

You can create and modify different types of layers:

**Text layers:**
- Set text content, font, size, and color
- Position text anywhere in the composition
- Adjust timing and opacity

**Shape layers:**
- Create rectangles, ellipses, polygons, and stars
- Set fill and stroke colors
- Customize size and position

**Solid layers:**
- Create background colors
- Make adjustment layers for effects

### 🕹 Animation

You can animate layers with:

**Keyframes:**
- Set property values at specific times
- Create motion, scaling, rotation, and opacity changes
- Control the timing of animations

**Expressions:**
- Apply JavaScript expressions to properties
- Create dynamic, procedural animations
- Connect property values to each other

## 🛠 Available MCP Tools

The original tools are below; the Plus tools are listed under [What's added in Plus](#-whats-added-in-plus).

| Command                     | Description                            |
|-----------------------------|----------------------------------------|
| `create-composition`        | Create a new composition               |
| `run-script`                | Run a JS script inside AE              |
| `get-results`               | Get script results                     |
| `get-help`                  | Help for available commands            |
| `setLayerKeyframe`          | Add keyframe to layer property         |
| `setLayerExpression`        | Add/remove expressions from properties|
| `setLayerProperties`        | Set layer properties (position, scale, rotation, opacity, blendMode, threeDLayer, trackMatteType, enabled, etc.) |
| `batchSetLayerProperties`  | Apply properties to multiple layers   |
| `getLayerInfo`              | Get layer info (position, 3D status)  |
| `createCamera`              | Create camera layer                   |
| `createNullObject`          | Create null object for animation      |
| `duplicateLayer`            | Duplicate a layer                     |
| `deleteLayer`               | Delete a layer                        |
| `setLayerMask`              | Create/modify layer masks             |

## 👨‍💻 For Developers

### 🧩 Project Structure

- `src/index.ts`: MCP server implementation (original tools)
- `src/plus-tools.ts`: the Plus tools and the request-id round trip to the panel
- `src/scripts/mcp-bridge-auto.jsx`: Main After Effects panel script; the Plus commands are the `plus*` functions, routed through `dispatchCommand`
- `dist/`: the self-contained server (`server.mjs`) and panel script the plugin runs. After changing `src/`, run `npm run bundle` and commit `dist/`
- `.claude-plugin/`, `.mcp.json`, `skills/`: the Claude plugin (manifest, marketplace catalog, server config, bundled skills)
- `install-bridge.js`: Script to install the panel in After Effects

### 📦 Building the Project

```bash
npm run build
# or
yarn build
```

**Note:** This project uses esbuild for fast builds, replacing the previous TypeScript compiler approach that could run out of memory on larger codebases.

### 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Credits and License

After Effects MCP Plus is a modified version of [after-effects-mcp](https://github.com/DaxPerera/after-effects-mcp) by DaxPerera (Dakkshin) and its contributors, used under the MIT License. The original copyright notice is kept in [LICENSE](LICENSE); the Plus additions are released under the same license.
