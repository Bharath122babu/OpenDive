<p align="center">
  <img src="docs/assets/opendive.svg" width="100%" alt="OpenDive — Talk through a task. Review each move." />
</p>

# OpenDive

**A voice and text assistant for your Windows desktop.** Ask a question, find a control, or walk through a task one action at a time. OpenDive can tell you where a button is, move the pointer to it, or propose a click. You choose how far to go.

[Install](#install-on-windows) · [First task](#your-first-task) · [Controls](#floating-bar) · [Architecture](#how-a-request-travels) · [Troubleshooting](#troubleshooting) · [Manual tests](docs/WINDOWS-LIVE-TEST.md)

| 🎙️ Listen | 🧠 Interpret | 👁️ Observe | 🔊 Reply |
| --- | --- | --- | --- |
| Whisper Small | Qwen3-VL 4B | Windows accessibility and screenshots | Kokoro |
| CPU | Local llama.cpp over Vulkan | Foreground window | CPU |

> [!IMPORTANT]
> The local assistant is in development. The latest session, interruption and recovery changes await [manual validation on Windows](docs/WINDOWS-LIVE-TEST.md). The examples below describe intended behavior.

## Install on Windows

Use **Windows x64**, **Python 3.13** and a **Vulkan-capable GPU**. Allow about **3.8 GB** for model downloads, plus space for dependencies and extraction. The local setup needs no hosted API key.

**1 · Get the project** — If you already have the repository, open PowerShell in its root and skip this step.

```powershell
git clone https://github.com/Bharath122babu/OpenDive.git
cd OpenDive
```

**2 · Install once** — The model installer checks file hashes before accepting the downloads.

```powershell
cd desktop
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[local-voice]"
.\.venv\Scripts\python.exe -m opendive.models
```

**3 · Start the floating bar** — Run this from `desktop` each time. Leave the console open.

```powershell
.\.venv\Scripts\python.exe tools/launch_local.py
```

<details>
<summary><b>Already have the models, or want the basic bar?</b></summary>

The launcher looks in `~/.opendive/models`. To reuse an existing installation, set `$env:OPENDIVE_MODELS` to its directory in the same PowerShell session before starting the launcher. See [local setup and voice settings](docs/LOCAL-VOICE.md).

For the basic command bar, install the base package in a virtual environment from `desktop` with `python -m pip install .` and start it with `python -m opendive`. The full walkthrough below uses the local Qwen launcher.

</details>

## Your first task

Start with a window you can safely share. Try the Chrome profile picker if it shows a **Guest mode** button. Otherwise, substitute a visible button in an app you know.

| Step | What you do | What to look for |
| :---: | --- | --- |
| **01** | Tap **Talk** or choose **Chat → Send**. Ask “Show me Guest mode.” | OpenDive asks permission to inspect the window. |
| **02** | Allow inspection and bring the picker to the front as the bar hides. | Check the proposed control and preview. You have about 1.5 seconds to switch windows. |
| **03** | Approve the pointer move. | The pointer should land on the button without opening it. |
| **04** | Say “Click that.” | OpenDive should identify the same named control again and request a separate click approval. |
| **05** | Approve only if the target is correct. | Check that Chrome actually opened a guest window. A sent click alone cannot prove success. |

> [!TIP]
> Try changing just the verb. **“What does this button do?”** asks for an explanation. **“Show me the button”** asks for a pointer move. **“Click it”** asks for an action.

### Floating bar

| Control | When to use it |
| --- | --- |
| **Talk** | Speak a request. Use headphones for follow-up conversation. |
| **Chat → Send** | Type a goal or edit an interrupted transcript. |
| **Highlight** | Check a proposed point or click with a temporary marker. |
| **Approve one action** | Allow the displayed input after checking its target. |
| **Resume** | Request another plan for unfinished work in the original window. |
| **Stop** | Cancel pending work and clear desktop context. Already delivered input remains in the app. |
| **Options → Forget** | Clear desktop and text conversation memory. |

On Windows, check **Options** for the registered global stop shortcut, <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Esc</kbd>. Use <kbd>Esc</kbd> when the bar has focus.

## What you can ask

```mermaid
mindmap
  root((OpenDive))
    Talk
      Whisper transcription
      Kokoro replies
    Ask
      General questions
      Explain a window
    Guide
      Locate a control
      Point without clicking
    Act
      Launch an app
      Type and navigate
    Stay in control
      Review a proposal
      Correct or stop
```

[Edit diagram source ↗](docs/diagrams/capabilities.mmd)

## How a request travels

The local launcher sends **text first**. Qwen can answer an ordinary question or propose an app launch before capturing a screen. When a request needs the window, OpenDive asks for access. The diagram shows the default approval settings.

```mermaid
flowchart TD
    V([Talk]) --> W[Whisper]
    T([Chat]) --> Q
    W --> Q{Qwen interprets the goal}
    Q -->|Conversation| A[Answer or clarify]
    Q -->|Open an app| L[Propose installed app]
    Q -->|Use this window| C{Allow inspection?}
    L -->|Approved| O[Launch on Windows]
    O -->|More work requested and authorized| F
    C -->|Yes| F[Observe window and controls]
    C -->|No| S([Stop])
    F -->|Question| A
    F -->|Action| P[Propose one input]
    P -->|Review| R{Approved and current?}
    R -->|No| S
    R -->|Yes| E[Send input]
    E -->|More steps| F
    E -->|Final pointer move| D([Report movement])
    classDef mint fill:#d1fae5,stroke:#059669,color:#064e3b
    classDef blue fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef violet fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    classDef gold fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef coral fill:#ffe4e6,stroke:#e11d48,color:#881337
    class V,T,A,D mint
    class W,F,O,E blue
    class Q,L,P violet
    class C,R gold
    class S coral
```

[Edit diagram source ↗](docs/diagrams/routing.mmd)

### From pointing to clicking

This sequence follows the first task. The previous label helps resolve “that.” The previous approval applies only to the pointer move.

```mermaid
sequenceDiagram
    autonumber
    actor U as You
    participant B as OpenDive
    participant M as Local Qwen
    participant W as Windows
    rect rgb(219, 234, 254)
    U->>B: Show me Guest mode
    B->>M: Interpret the request
    M-->>B: Locate only
    B->>U: Ask to inspect the picker
    U-->>B: Allow inspection
    B->>W: Read visible controls
    W-->>B: Labels and bounds
    B->>M: Match the requested control
    M-->>B: Guest mode
    end
    rect rgb(209, 250, 229)
    B->>U: Review pointer move
    U-->>B: Approve
    B->>W: Recheck and move
    Note over U,W: The profile is still unopened
    end
    rect rgb(237, 233, 254)
    U->>B: Click that
    B->>M: Resolve the follow-up
    M-->>B: Use the previous named target
    B->>U: Request fresh inspection
    U-->>B: Allow
    B->>W: Locate the label again
    alt Unique target in the same window
        B->>U: Review click
        U-->>B: Approve
        B->>W: Recheck before sending one click
    else Target missing or ambiguous
        B-->>U: Pause without clicking
    end
    end
```

[Edit diagram source ↗](docs/diagrams/follow-up.mmd)

### What the session remembers

OpenDive keeps recent context in memory. A proposal ties one possible input to the window and image reviewed for it. These are Python objects, not database tables.

```mermaid
classDiagram
    direction TB
    class DesktopSession {
        turns
        last
        until
        begin()
        clear()
    }
    class DesktopGoal {
        goal
        target
        history
        deadline
        advance()
        verify()
    }
    class Engine {
        generation
        pending
        plan()
        approve()
        cancel()
    }
    class Proposal {
        generation
        created
        target
        message
    }
    class Frame {
        digest
        size
        origin
    }
    class Action {
        kind
        x
        y
        key
        text
    }
    DesktopSession "1" --> "0..1" DesktopGoal : remembers
    DesktopGoal --> Engine : requests planning
    Engine --> "0..1" Proposal : holds pending
    Proposal --> "0..1" Frame : reviewed window
    Proposal --> "0..1" Action : proposed input
```

[Edit diagram source ↗](docs/diagrams/session.mmd)

| Boundary | Default | What happens at the limit |
| --- | --- | --- |
| Recent conversation | 3 exchanges | Older context drops out. |
| Desktop task | 8 inputs · 3 minutes | Inspect the result before starting another task. |
| Pending approval | 30 seconds | Request a fresh proposal. |
| Local provider | 48 requests per session | Byte and token budgets may stop requests sooner. |

The [local profile](desktop/config/qwen-local.json) sets the inference budgets. The [session and planner](desktop/opendive/agent.py) manage the goal. The [execution engine](desktop/opendive/core.py) checks approval and screen freshness.

> [!NOTE]
> The four diagrams are embedded directly in this README. Their [editable Mermaid sources](docs/diagrams) use the same names as the source links above. Update both copies when changing a diagram.

## Troubleshooting

<details>
<summary><b>The bar says “Local commands” and ignores ordinary questions</b></summary>

Close the basic bar, launch `tools/launch_local.py` from the virtual environment and check that **Manual tools and file workflows** is off. Look for the Qwen indicator.

</details>

<details>
<summary><b>The window changed or the pointer landed in the wrong place</b></summary>

Press **Stop**. Bring the intended window to the front, pause animations and try a unique visible label. For an unfinished task that moved to a different window, inspect the destination first and explicitly ask to continue in that window.

</details>

<details>
<summary><b>I want to interrupt a plan by speaking</b></summary>

Enable **Options → Listen for corrections during local planning**. Speech can invalidate a pending decision while the local model plans. The transcript may appear only after inference returns. Review it before sending. Use **Stop** for immediate cancellation of pending work.

</details>

<details>
<summary><b>What can the assistant see?</b></summary>

A captured window can include content covering it. Close private windows and notifications before allowing inspection. The local launcher uses a loopback model server. Other providers have different data paths. Review the [provider guide](docs/PROVIDERS.md) before changing profiles.

</details>

## Explore the project

| I want to… | Start here |
| --- | --- |
| Configure voice or troubleshoot installation | [Local models](docs/LOCAL-VOICE.md) · [User guide](docs/USER-GUIDE.md) |
| Measure accuracy and latency | [Real Windows test plan](docs/WINDOWS-LIVE-TEST.md) · [Performance notes](docs/PERFORMANCE.md) |
| Work with files or Blender | [Optional workflows](docs/WORKFLOWS.md) |
| Follow the implementation | [Floating bar](desktop/opendive/ui.py) · [Accessibility](desktop/opendive/accessibility.py) · [Windows input](desktop/opendive/native.py) |
| Explore the separate Rust migration | [Rust core](rust/app) · [Source inventory](rust/SOURCE_INVENTORY.md) |

## License and origins

OpenDive builds on Opensky. The [MIT license](LICENSE) retains the original attribution. Third-party dependencies retain their respective licenses.
