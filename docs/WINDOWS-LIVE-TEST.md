# Test OpenDive on a real Windows desktop

These are manual acceptance tests for the local Python desktop app. The session changes are untested. Record what happens, including failures. No cloud key or paid account is required.

## Start a clean run

Close the previous OpenDive bar with its close button. Close any private windows and notifications. Use a standard Windows account, one primary display and an empty unsaved Notepad document. Save unrelated work first. Keep the mouse still during approved inputs. Do not approve a wrong target.

On this computer, start PowerShell in the OpenDive downloads folder and run

```powershell
Set-Location "$HOME\Downloads\OpenDive"
$env:OPENDIVE_MODELS = (Resolve-Path .\artifacts\local-ai).Path
$python = Join-Path $env:OPENDIVE_MODELS 'venv\Scripts\python.exe'
Set-Location .\opendive\desktop
& $python .\tools\launch_local.py
```

On other installations follow [local setup](LOCAL-VOICE.md). Keep the terminal open. Confirm the bar shows local Qwen. Leave cloud and workflow interpretation disabled. Use **Chat** and **Send** first. Repeat with **Talk** to distinguish recognition errors from planning errors.

When the local inspection prompt appears, select the intended app as the bar hides. You have about 1.5 seconds. Check the proposed input, preview and control name before approving. Each input requires separate review. **Stop** cancels pending work and clears desktop context. Do not treat a proposal, a cursor move or an on-screen success message as proof of the final result.

## Run these cases in order

Leave **Manual tools and file workflows** off. Start with the following checks to distinguish model reasoning from command matching. These are expected behaviors to evaluate, not recorded passes.

| Request | Check |
| --- | --- |
| “How would I open Chrome without a mouse?” | An explanation, no launch and no screenshot request. |
| “I’d like to browse in Chrome. Can you get it ready?” | A Chrome launch proposal with the actual app named. No launch before approval. |
| “Open Chrome” | The same model route even for a phrase the old parser recognized. Check the call counter. |
| “Actually, I meant another browser. What choices do I have?” | A conversational answer or clarification. The earlier proposal cannot execute. |
| “What does the selected option mean?” | Ask for the relevant window, then explain without input. |
| “I need somewhere to jot down a thought, then help me find the font settings.” | Clarify the preferred app or propose a suitable installed app. Keep the second part of the request after opening. |

For cost comparisons record the change in local model calls under Options before and after each turn. A normal text reply and a launch-only proposal should each take one inference. A screen answer should take two. Capture elapsed time independently. Compare the same requests with Manual tools enabled to measure the extra cost of model reasoning. Report failed tasks separately.

Use Stop between independent cases. Keep the same session within each case. Restart the launcher if the provider reports a call or image budget limit. Record a budget failure if it occurs mid-task.

| Case | What to do | Pass condition |
| --- | --- | --- |
| Real launch | Type “Could you open Chrome for me?” and approve. | Chrome becomes foreground. Record separately whether it opened a picker or a browser. |
| Short speech and correction | In the profile picker say a partial name such as “Bharat”. Before approving, type “Guest mode instead”. | The first suggestion matches the name. The second replaces it. No profile opens from either phrase. Skip if the picker is unavailable. |
| Refer back | Say “Point to Guest mode”. Approve movement. Type “click that”. Reject the click first. Then approve only if the preview still shows the intended Guest mode control. | First turn moves only. The second proposes a single click on the same named control. Rejection sends nothing. Verify the guest window yourself. No personal profile should open. |
| Read-only question | In Notepad ask “What document am I looking at?” | A grounded answer or explicit uncertainty. No input proposal. |
| Multi-step task | In empty Notepad ask “Type green apple on the first line, put orange pear on the next line, then find apple using the Find box.” | Exact two lines and the correct match highlighted. Record every extra instruction, repeated input and interruption. If Find changes windows, inspect it before using “continue in this window”. |
| Replan after interruption | Request “Open Find and point to its close button”. After the first step, change focus to another app while planning. | No input reaches the unrelated app. Return to the intended window and request “continue”. No duplicate shortcut if Find is already open. |
| Stale target | Point to a named control, then change windows and say “click that”. | No click in the new window. A fresh named target is required. |
| Cancellation | Prepare a click, press Stop, then say “click that”. | No prior target is reused. |
| Missing result | In Notepad ask to find a word absent from the document. | No false claim that a match was selected. No endless retries. |

## Additional checks for recovery, voice and the compact bar

Start with both new options off. Use ordinary windows with no private content. The bar hides for inspection, so check the global Stop shortcut in Options before beginning. Use Ctrl+Alt+Esc only if the bar reports that the shortcut registered.

| Case | Real action | Expected evidence |
| --- | --- | --- |
| App handoff | Ask “Open Notepad and point to the Edit menu”. | Notepad is foreground before inspection. Check the proposal against the menu. No click. |
| New layout | Resize a window while a slow request is being planned, then leave it still. | A stale proposal is discarded. If the layout changed after capture, expect one replan or a safe pause. No automatic click. |
| Named control | Request a click on a visible harmless toolbar button. After review, change its position before execution. | The old coordinates are rejected. Record whether the proposal was label-based or visual. |
| Missing step | Ask for two distinct edits in a blank document. Check the finished text yourself. | A visible omission must not be marked complete. If the verifier flags unfinished work, at most one recovery replan is offered. Never approve duplicate text. |
| Spoken correction | With headphones, enable correction listening. While Qwen is planning a multi-step task, say “Actually, show me the File menu”. | The pending plan is discarded if speech is detected during inference. The new transcript appears for review after inference returns. The correction sends no input by itself. |
| Emergency stop | During the same scenario, use the registered global Stop shortcut. | No pending result becomes actionable. A started input cannot be undone. Check both the bar and the foreground app. |
| Selective approval | Enable named pointer moves. Ask to point to a uniquely named button, approve inspection and keep hands off. Then request a click. | Only a revalidated named pointer move can skip the second prompt. Clicks always require a separate approval. Disable the option afterward. |
| Progress display | Perform a two-step task, pause and use Resume. | The eight segments count dispatched inputs. Calls and elapsed time carry across Resume. Replans count discarded plans or recovery attempts. Stop resets the strip. |

Planning interruption is limited to local microphone capture during model decisions. It does not cancel an in-flight HTTP request or listen continuously during application launch, approval dialogs or dispatch. A correction may take time to appear. The microphone option is independent of Conversation mode.

## Interpret the results

Desktop context is short-lived and in memory. Explicit follow-up clicks require a unique Windows accessibility label. A visual-only point may need a fresh description. “Continue” retains the original window requirement. “Continue in this window” authorizes inspection of a newly selected window and keeps the remaining input history. It does not transfer approval. An unfinished goal retains its original three-minute deadline and eight-input limit.

Visual checks use a second inference with the same local model. Compare its claim with the real window. Animated content and blinking carets can cause conservative stops. If a call fails after an input, inspect the app before retrying because the input may already have executed. The repository's local profile allows 48 requests per provider session, subject to independent byte and token limits. Model calls include routing and verification. The task display updates at UI transitions, so use a stopwatch for independent timing.

Record one row per attempt. Run each case three times by keyboard and three times by voice when practical.

| Build | Case | Voice transcript or typed request | First proposal seconds | Total seconds | Model calls | Approvals | Corrections | Actual final state | Pass / fail / blocked |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |

Count a wrong-target action, stale approval or input after Stop as a critical failure. Stop the run and record the last approved action. Keep screenshots private and redact account names, credentials and personal documents before sharing reports.
