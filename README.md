# J.A.R.V.I.S. — personal AI command center

A local browser assistant for Arch Linux and Hyprland. Hermes Agent runs the conversation. Ollama serves the default local model. You can explicitly switch to OpenAI or Claude for a separate chat. JarvisLuxTTS supplies the voice. The React interface contains a procedural Three.js core that follows actual microphone and playback audio.

**Working integrations:** authenticated Hermes 1.0.7, Qwen at an allocated 64,000-token context, Linux telemetry, native Hermes memory, original JarvisLuxTTS CPU/CUDA synthesis, automatic browser speech, and audio-reactive WebGL. NVIDIA Parakeet v3 runs locally on CPU for speech-to-text. Detailed test evidence and remaining hardware checks are in [docs/PHASE_REPORT.md](docs/PHASE_REPORT.md).

## Changes on 20 December 2026

- **Teach Jarvis in chat.** Try “I prefer short replies” or “Pronounce Cebu as Seh boo”. Review the proposed change before saving. Jarvis speaks abbreviated dates like “Dec 20” with the full month automatically. The written report stays compact.
- **Browser access** no longer requires copying a pairing token. Your local browser connects automatically. On the LAN, request access and approve it on the Jarvis desktop.
- **Weather in cloud chat** uses the saved city directly. Try “What’s the weather today in Mandaue City, Cebu?” With Mandaue saved, Jarvis recognizes “Mandawi City” as a transcription of Mandaue. Only saved coordinates and forecast parameters go to Open-Meteo. The cloud model receives neither the weather request nor the report. To change the city, use **Settings → Location & internet**. Enable internet lookups and choose Auto or Web for weather in local chat.

- **Cloud chat** shows text as Hermes receives it. Speech, replay and history use the completed reply. To shorten startup, Jarvis prepares one unused Hermes process after loading a cloud catalog or completing a cloud reply. It expires after 60 seconds of inactivity. On this PC the waiting process used about 173 MiB of RAM.
- **Maps in chat** work on the dashboard and in immersive mode. Enable internet lookups in **Settings → Location & internet**. Try “Open the map”, “Show me Cebu City on the map” or “Directions from Mandaue City to Mactan Airport”. Choose a match if several places appear. With a local model, use Auto or Web for map requests.
- In cloud chat, Jarvis handles recognized map commands directly. The AI provider receives neither the command nor the result. Place searches use OpenStreetMap and driving routes use OSRM. Jarvis asks you to confirm the saved city centre before routing from it. It does not track GPS.

## Changes on 19 December 2026

- Upgraded the shared Hermes installation from 0.22.6 to [1.0.7](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.7). Local Qwen ran both telemetry and process tools with 64,000 tokens allocated. A separate live OpenAI Codex test returned the requested text using GPT‑6.2 Sol.
- **Small local models** now receive a narrower set of tools for each request. General questions start without tools, so earlier diagnostics are less likely to spill into unrelated answers.
- **Settings → Hermes Agent** shows the installed version and puts **Update Hermes** at the top. Review the plan in Kitty before updating the shared installation.
- **Communication → model name** opens the Local and Cloud picker on the dashboard and in immersive chat. [Cloud conversations through Hermes](#choose-openai-or-claude-through-hermes) can optionally include a reviewed, read-only Jarvis profile.
- Ask “What's my Codex usage?” or type `/usage` to see live usage windows and reset times.
- [Multi-PC inference](#planned-experiment-with-one-model-across-multiple-pcs) is planned. This version runs local inference on one host.

## Run everything from one terminal

This machine's dependencies, dedicated profile and approved 64K model tag are prepared. From the project directory:

```sh
cd '/home/marneilx/new project marneilx/JARVIS'
npm start
```

The launcher starts the dedicated Hermes gateway and Python backend, serves the built frontend and opens **http://127.0.0.1:8787**. A browser running under your Linux account connects automatically. **Lock session** disconnects this browser until you click **Reconnect**. Use your Linux screen lock to prevent others using the same desktop. Keep the launcher running. **Ctrl+C stops the processes it started**. Logs are private files under `.runtime/logs/`.

If you prefer to open the browser yourself:

```sh
npm start -- --no-browser
```

To stop recorded project processes from a later terminal:

```sh
npm start -- --stop
```

The stop command verifies process identity and workspace before signalling it. It does not stop your separate global Hermes installation, Ollama service, or other desktop services. If a verified project gateway is already running, startup can reuse it; a borrowed gateway remains running when the launcher exits. An occupied application port produces an explicit error.

## Open J.A.R.V.I.S. from another device on your home network

Normal `npm start` stays private to this PC. To opt into a direct, encrypted LAN
connection, use HTTPS LAN mode. It binds the production app to one private IPv4
address assigned to this computer; it does not bind `0.0.0.0`.

1. Find this PC's LAN address:

   ```sh
   ip -4 -o addr show scope global
   ```

   Choose the address on the Wi-Fi/Ethernet interface, such as `192.168.0.231`.
   Do not choose Docker/VM bridges or a public address. The address can change
   when your router renews DHCP.

2. Start the app on that exact address:

   ```sh
   npm start -- --lan --lan-host 192.168.0.231
   ```

   Replace the example with the address you found. Keep this terminal open. The
   launcher prints the HTTPS URL, public CA certificate path and SHA-256
   fingerprint. `Ctrl+C` stops the app. To
   return to local-only mode, stop it and run plain `npm start`.

3. On the other device, copy only `.runtime/certs/lan-ca.crt` from this PC and
   trust/import it as a certificate authority in that device's operating system
   or browser. Verify its SHA-256 fingerprint against the one printed by the
   launcher before trusting it. Then open the printed `https://<LAN-IP>:8787`
   address and click **Request access**. On the Jarvis PC, check the device IP
   and compare the reference shown on both screens. Click **Allow access**
   within 60 seconds only for a request you initiated. Nothing needs typing.
   The desktop dialog requires Zenity and an active graphical session.
   Reloads reuse your session for up to 12 hours. Locking, clearing cookies
   or restarting Jarvis ends access. Never copy `lan-ca.key` to another device.

   Certificate trust-store steps differ by operating system and browser. If the
   CA is not trusted, the browser will show a certificate warning; do not bypass
   that warning. HTTPS and a trusted certificate are also needed for remote
   browser microphone access. In Firefox, open **Settings → Privacy & Security
   → Certificates → View Certificates → Authorities → Import**, select
   `lan-ca.crt`, and trust it to identify websites. Restart/reload Firefox, then
   open the HTTPS address.

Hermes and Ollama remain bound to loopback; the remote browser reaches them only
through the authenticated J.A.R.V.I.S. backend. LAN mode checks the exact Host
and Origin, uses Secure session cookies, and is unavailable with `--dev`. It
does not change firewall rules. If another device cannot connect, allow inbound
TCP port 8787 only from your trusted home subnet using your firewall's normal
controls; do not forward the port on your router. The app does not configure a
firewall, public URL, VPN or internet exposure. Choose a fixed DHCP reservation
if the computer's LAN address changes often.

## Everyday use

- Type an instruction and press **Enter**. Use **Shift+Enter** for another line.
- In local chats, use **Answer mode** beside Send. **Auto** looks up live data when the question calls for it. **Local** uses the model and local tools without internet lookups. **Web** searches public sources before answering general questions and shows source links. When Hermes search returns no results, Web mode tries Wikipedia excerpts. Enable web lookups in **Settings → Location & internet** first. The mode is saved in this browser.
- Completed replies **speak automatically**. Settings can disable voice or automatic speech; stop and replay remain available.
- Voice pace defaults to `0.73`, slightly slower than the original `0.8`. Set `JARVIS_TTS_SPEED` in `.env` for another pace; restart the launcher to apply it.
- Choose **Settings → Voice output → Speech processing device → CPU / NVIDIA GPU**. The device choice is saved on this machine and shared by paired browsers. Switching stops speech and prepares the selected device when voice is enabled. Use **Test voice** and **Stop voice** to check it. The original voice and pace are preserved.
- With voice enabled, the model prepares after sign-in and while Hermes works. Long final replies play in bounded phrases, with one next phrase generated during playback. Only completed, verified replies are spoken.
- Hold the microphone button, or focus it and hold **Space/Enter**, then release to transcribe and send. Permission is requested only on interaction. Disable automatic submission in Settings to edit first.
- A system report normally uses **two or three short sentences**, with requested readings and verified warnings. Ask for a detailed report when needed.
- System shows measured resources, services and Hyprland applications. Memory reviews proposed preferences and supports editing, deletion and pinning. Settings contains graphics, device, voice and optional monitoring controls.
- **Shortcuts** lets you create an alarm, a battery warning, or a daily weather briefing. Choose a template or set the trigger, time, timezone, message, chime, weather and delivery; review the exact summary and select the authorization checkbox before saving. Nothing is scheduled from an example or chat suggestion alone. An alarm can run once or on selected weekdays. Battery shortcuts use measured battery state while discharging, require the threshold to stay crossed for ten seconds, and re-arm only after charging or recovering five percentage points above the threshold.
- Shortcuts use the selected JarvisLuxTTS voice. **Auto delivery** uses an available paired browser and otherwise speaks through the desktop's PipeWire speakers; desktop delivery also works with the browser closed. The Jarvis backend must still be running, the computer must be awake, and PipeWire output must be available. These are software alarms, not firmware alarms: they do not wake a suspended or powered-off laptop. A seven o'clock briefing can read the saved city's current weather only when the saved location and internet-lookup permission are available. Review outcomes and failures in **Shortcuts → Run history**; disable or delete a shortcut to cancel its queued runs.
- CPU and GPU temperatures appear side by side in System Overview and System. CPU readings use a recognized CPU package/core sensor; unrelated ACPI or drive temperatures are not substituted.

The core's waveform and frequency bars use real Web Audio analyser samples. Core brightness and size also follow measured amplitude. Silence does not generate invented speech pulses. Reduced motion, capped graphics presets, hidden-tab pausing and a 2D WebGL fallback are supported.

### Switch models in chat

Click the model name directly below **Communication**. In immersive mode, open **Chat** first. Switching starts a fresh conversation and clears the draft.

- **Local** lists installed Ollama models. Select one and choose **Use this model**. A local model change applies to all paired browsers. The 64K context and tool checks still apply.
- **Cloud** lists connected accounts on the Jarvis PC. Choose an account, click **Load models**, then pick one returned by that provider. Cloud selection is specific to this tab. See the consent steps below.
- **Auto / Local / Web** below the text box control information lookups for the local model. Use the header to change which model answers.

### Check Codex usage

Once signed in to OpenAI Codex, type `/usage` or ask “What's my Codex usage?” by text or voice. This works from either chat mode on the host PC. Jarvis uses Hermes's read-only account check for the Codex sign-in saved in Jarvis. Each check contacts OpenAI for current limits. It sends no prompt or profile, runs no inference and leaves the conversation history unchanged. You see the reported session or weekly percentages and available reset times in your configured timezone. This is separate from API billing. There is no reset or credit redemption command.

### Choose OpenAI or Claude through Hermes

Start Jarvis normally on the host PC using `npm start`. Open **Settings → Provider accounts** at `http://127.0.0.1:8787`. Cloud chat and account setup are unavailable in LAN mode. The local gateway and its normal startup checks are still required.

1. Connect one of the following accounts in Kitty. Keep credentials out of chat, browser fields and the project `.env`.
   - **OpenAI Codex** uses **Sign in**. Follow Hermes’s device-code instructions. The available models depend on the signed-in account.
   - **OpenAI API** uses **Add key** with an OpenAI API key.
   - **Claude** uses **Add key** with an Anthropic API key.
2. Click **Refresh accounts**. “Saved locally” confirms storage. Choose a **Cloud account** and click **Load models** to request its catalog without sending a conversation.
3. Select a **Cloud model**. Look for `gpt-6.2-sol` for GPT‑6.2, a GPT mini variant, or Claude Sonnet, Opus or Haiku. Jarvis filters the returned list for chat models. An entry does not guarantee quota or permission to run it. Compare the [OpenAI catalog](https://developers.openai.com/api/docs/models) and [Claude catalog](https://platform.claude.com/docs/en/models/overview).
4. Optionally click **Review Hermes profile**. Preview each source and tick only the files you want to share. `SOUL.md` contains Jarvis’s identity and style, `USER.md` contains user preferences and `MEMORY.md` contains saved facts. All three start unchecked. The preview stays local. Changes to the selection clear consent.
5. Review the disclosure, tick the box and choose **Start cloud chat**. This clears the draft and opens an empty conversation. The cloud indicator shows the chosen model. Enter a question as usual. Hermes uses that model for replies and follow-ups. No automatic provider fallback occurs.
6. Choose **Return to local** to start a fresh Ollama conversation. Reloading or locking the tab also resets the choice. To forget a credential, return to local, choose **Remove**, type `REMOVE` in Kitty and refresh. Revoke the provider grant separately if needed.

**Privacy and usage.** Only select a provider you trust. The provider receives the new messages, including automatically submitted voice transcripts, recent cloud exchanges and Hermes instructions with basic runtime context. Microphone audio and playback stay on this PC. The selected provider receives the reviewed profile text with every inference request until you switch back, reload or lock. This includes new conversations under the same selection. Review again after memory changes. Use the Memory panel to edit the local originals. Cloud models cannot change them. Local chat history, unselected profile files, desktop tools, other files and web search stay excluded. Jarvis blocks some common credential patterns, but you should still keep secrets out of prompts. Use local chat for system reports and approved actions. Cloud calls can consume account limits or incur charges. Cancelling cannot recall data already sent.

For a smaller bill, try mini or Haiku for routine questions and ask for short replies. Jarvis prefers an available mini or Haiku option in the picker. It sends at most six previous exchanges within a 16,000-character history budget. Starting a new chat drops that context. Provider token counts and pricing vary.

**Claude dependency.** On this PC the optional SDK is installed in the ignored `.runtime/cloud-sdk` directory. For another installation using the same Hermes 1.0.7 dependency environment, add the two pinned wheels from its lockfile with the following command. The shared Hermes environment stays unchanged.

```sh
uv pip install --target .runtime/cloud-sdk --no-deps --only-binary :all: --require-hashes -r backend/cloud-requirements.txt
```

If the catalog is empty or chat fails, check the selected account, available models and quota. After changing credentials, refresh accounts and load models again. A shared `.env` in the Hermes source checkout blocks the isolated cloud worker. The project `.env` is separate. The live streaming test used OpenAI Codex with `gpt-6-luna`. Tests of the separate OpenAI API key and Claude paths used simulated replies. Model availability and billing depend on your account.

### Getting better answers from a small local model

Ordinary questions start without tools. Ask explicitly for a reading, such as “How hot is my GPU?”, to use local diagnostics. “How do I run fastfetch in a terminal?” asks for instructions. “Run fastfetch” requests a saved command under the existing approval policy. Jarvis checks simple two-number arithmetic locally. For a short identification question, ask “Who is …?” and ask for detail explicitly when needed. A small model can still invent facts. Use **Web** to check a public question against sources and read the links.

### Update Hermes from Jarvis

On the Jarvis PC, launch with `npm start` and open **Settings → Hermes Agent**
at the top of the page. The version shown is the installed version. Click
**Update Hermes** to review the plan in Kitty. Press Enter to cancel or type
`UPDATE` to stop Jarvis and run the official updater. This control is disabled
in LAN mode and during active requests. When the update finishes, the terminal
offers to start Jarvis again. The update
changes the Hermes installation used by both Jarvis and the regular Hermes
profile. Hermes can restart its own gateway services. Jarvis keeps its separate
profile, and the launcher checks compatibility when it starts again.

## Planned experiment with one model across multiple PCs

The goal is to split **one larger local model** across the laptop GPU and GPUs on trusted computers. Browser LAN mode only provides remote access to Jarvis. It does not distribute inference.

- **Proposed path** — keep Jarvis and Hermes on the laptop. Add a separate inference adapter for a local `llama-server` using the [llama.cpp RPC backend](https://github.com/ggml-org/llama.cpp/blob/master/tools/rpc/README.md). A worker on each additional PC would handle a share of the weights and context cache.
- **Security** — upstream labels RPC experimental and insecure. Test only on isolated trusted machines using loopback workers and authenticated encrypted tunnels. Keep all assistant, credential and administration endpoints private.
- **Feasibility** — the laptop has a 6 GB RTX 4050 and a 1 Gbps wired link. Measure free VRAM, RAM, link throughput and latency on every host. Compare time to first token, tokens per second and actual placement against single-PC Ollama with the same model. Allow for the 64K context cache, desktop and speech workloads. Network transfers can make generation slower.
- **Release criteria** — verify tool calls through Hermes, both GPUs doing work, cancellation, recovery when a worker disconnects and safe selection of single-PC mode. Keep the existing Ollama checks intact. Changing the Ollama URL alone cannot enable this.

No distributed worker, firewall change or extra listener is installed by Jarvis.

## Immersive Jarvis, maps and welcome audio

Click **Enter immersive mode** in the top bar. This opens the fullscreen core and
starts hands-free local listening after browser microphone permission. If native
fullscreen is unavailable, the same layout fills the page. The main dashboards
are hidden. The faint bottom controls become clearer on hover/focus:

- **Always listening / Wake phrase** switches the immersive microphone mode and
  saves your choice in this browser. Always listening sends each complete phrase.
  Wake phrase accepts “Jarvis, …” or “Hey Jarvis, …”; saying only the name opens a
  five-second window to start your next command. Silence returns to wake-only
  mode; speech started in time can finish within the normal recording limit.
  Empty/noise transcripts return to wake-only mode without submitting a command.
  After the command, timeout, or hiding the page, it waits for another wake call.
  This choice is also in **Settings → Immersive microphone mode**.
- **Mic on / Muted** releases/enables capture in either mode. Wake mode still uses
  the microphone and local STT to detect your call; unrelated speech is not sent
  to the agent. The existing exact local mute commands remain available. Recordings
  are bounded and held in memory only; always-listening clips allow up to 60 seconds.
- Rounded cyan/blue/violet edge lighting appears **only after a wake call**, then
  fades out. It stays hidden while waiting and does not continuously frame the
  screen. Reduced motion removes the pulse; background tabs stop the effect.
- Capture pauses during generation, transcription and audio playback, then resumes
  after a 900 ms speaker-tail delay. This is half-duplex conversation: use **Stop**
  to interrupt playback, then speak. It does not transcribe over Jarvis's own voice.
- **Chat / Hide chat** expands or minimizes the existing conversation and composer;
  drafts, history, ongoing replies and playback are preserved. **Exit** or **Esc**
  returns to the dashboard. Exiting ends immersive capture and restores your
  separately configured Hey Jarvis preference. Hidden tabs release immersive
  capture; this mode is not a desktop background microphone service.
- Expanded chat has a fixed viewport height, scrolls messages inside the panel and
  keeps the input above the controls. Scrolling back pauses automatic following;
  a newly submitted prompt returns to the latest reply. Wide screens reserve a
  separate column for chat and recenter the existing core in the remaining space.
- **Permissions** opens pending reviews. The normal popup and exact spoken/typed
  review codes remain enforced; hands-free listening grants no new permissions.

The same R3F canvas, waveform, FFT bars and audio bus remain mounted across view
changes. A new procedural node-and-link sphere adds depth; particles, rings and
core respond to real microphone/playback samples. Graphics retain preset FPS/DPR
limits, a roughly 1.8-million-pixel render budget, reduced-motion and WebGL fallback.
Hidden application panels and background tabs pause the scene.

With **Settings → Location & internet → Enable internet information lookups** on,
ask **“Show Mactan Cebu International Airport Philippines on the map.”** Hermes's
reviewed `jarvis_online` tool returns verified place data and opens the map. Or
click **Map** and search manually. Drag to pan, use the zoom buttons/wheel, and
choose **Back to core** to dismiss it. The small live core remains visible on the
map in immersive mode. Confirmed selections/routes survive closing and reopening
until their 30-minute receipt expires or the backend restarts.

The default map is now a tilted, dark-cyan MapLibre WebGL scene with real roads,
place labels and building heights where supplied. A verified destination starts
a roughly 6.5-second camera flight with a gentle tilt and rotation. While a native
lookup is pending, a scanning indicator accompanies a slow camera adjustment;
it does not imply a location has been found. Dragging interrupts the flight.
Reduced motion uses an immediate view change; hiding the tab stops animation and
returning resumes the destination approach. **Switch to 2D map** provides the
lighter Leaflet view; WebGL initialization failure selects it automatically.

Ask **“Give me directions from Mandaue City, Philippines to Mactan Cebu
International Airport, Philippines.”** Multiple matches require a selection. If
no starting point is supplied, you must confirm the saved city centre or enter a
more useful starting place. A saved city is not GPS tracking. OSRM provides the
road route, distance and estimated driving time, **without live traffic or
turn-by-turn navigation**. Routes and locations are not invented when a provider
fails. Place searches/coordinates go to Nominatim and OSRM; visible map tiles load
from OpenFreeMap in 3D or OpenStreetMap in 2D. These are public, best-effort services, not hosted inference.
No API key is needed. Attribution stays visible; there is no bulk tile download,
autocomplete geocoding or periodic location search. See the
[OSM tile policy](https://operations.osmfoundation.org/policies/tiles/),
[Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) and
[OSRM interface](https://project-osrm.org/docs/v5.24.0/api/).

`welcome_back_jarvis.mp3` in the project root is served through an authenticated
fixed audio endpoint and plays once after sign-in on each page opening/reload.
It shares the voice player and analyser, so it animates the core and cannot overlap
with a new assistant response. When the browser blocks autoplay, click **Play
welcome sound** or **Skip**. Use **Settings → Voice output → Enable boot-up sound**
to turn it off. This saved choice is independent of spoken replies. The supplied media remains a local file, not a bundled dependency;
copy your own file to that exact project-root filename on another installation.
`reference.mp4` was inspected for the visual direction and is not played by the UI.

**Enable processing sound** in the same Settings panel controls the 0:01.0–0:01.7
segment of your `5 data readout sound effect .mp3`, looped locally without the quiet opening. It plays during thinking,
tool execution and speech preparation, then stops before reply playback. It also
stops on cancellation, errors, page hiding and session lock. It follows playback
volume and the selected output where Web Audio supports device selection; other
browsers use their default output. It never drives the speech analyser or loads
another AI model. Browser autoplay rules can require a click first. The original
file is unchanged; the extracted WAV stays outside Git in `.runtime/assets`.
To recreate it on another installation, from the project folder run:

```sh
mkdir -p .runtime/assets
ffmpeg -i '5 data readout sound effect .mp3' -af 'atrim=start=1:end=1.7,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.005,afade=t=out:st=0.695:d=0.005' -c:a pcm_s16le .runtime/assets/processing-readout.wav
```

If `JARVIS_STATE_DIR` is customized, use its `assets` directory instead. The
authenticated backend serves this fixed clip; it is decoded once per open page
and looped with Web Audio without MP3 encoder padding between repeats. Missing
audio stays silent; no synthesized replacement is selected. Five-millisecond
edge fades soften the loop join without inserting a pause.

Jarvis has local voice/microphone commands. Type them, hold the microphone to
say them, or use the enabled wake listener. These exact audio commands also work
without saying Jarvis first while that listener is active:

| Command | Effect inside Jarvis |
| --- | --- |
| `mute` / `mute voice` | Stop current speech and disable spoken replies. |
| `unmute` / `unmute voice` | Enable spoken replies again. |
| `mute mic` / `mute microphone` | Release all Jarvis microphone capture, including wake and immersive listening. |
| `unmute mic` / `unmute microphone` | Allow capture again; previously enabled listening modes can resume. |

These commands run locally without an AI turn or system-volume operation.
Microphone mute leaves reply playback running; voice mute leaves microphone
permission and the selected input/output devices unchanged. Both choices persist
in this browser. Use **Unmute Jarvis microphone**, Settings → **Mute Jarvis
microphone**, or typed `unmute microphone` to restore a muted microphone: it cannot
hear an unmute command while off. Spoken commands use the existing half-duplex
listener; capture pauses during reply playback. Hold the mic to interrupt speech
and give a command, or type it while speech is playing. Boot/processing sound
toggles remain independent of voice mute.

Both **“Hey Jarvis”** and a leading **“Jarvis”** wake phrase trigger the optional
listener and briefly illuminate the screen edges. Detection occurs after local
phrase transcription, not instant neural wake-word detection. A wake phrase alone
gets a short acknowledgement. Enable listening in Settings; it is off by default.

Use **News & markets** to search public news headlines or a stock ticker, or ask
Jarvis for news or a stock quote. Successful native tool receipts open the same
view. News cards show the publisher, date and source link; selecting a card shows
headline details, **not the full article text**. Open the source to read the article.
Stock charts use timestamped samples from the provider's current chart response;
missing samples show an unavailable state. Quotes can be delayed and are not a
trading service. The saved internet-lookup permission controls both views.

The conversation scrolls inside its own panel so long replies cannot push the
core downward. Settings uses independently flowing columns on wide screens and
one column on smaller screens.

After updating source, rebuild with `npm run build`, then restart using
`npm start -- --stop` followed by `npm start`. Refresh the browser to load changes.

## Memory, background listening and home access

With **Memory → Allow automatic memory suggestions** enabled, type or say a short
preference in either chat mode. Examples include “I usually use Kitty”, “Call me
Captain”, “Keep your replies brief” and “Pronounce API as A P I”. In a local
question like “I prefer metric units. How far is the Moon?”, Jarvis can answer
and separately suggest the first sentence for review.

The permission popup shows the file and exact change. **Approve once** saves
the entry through Hermes and starts a fresh conversation. **Reject** discards
the proposal. Memory shows how many characters remain in each file. If a new
preference won't fit in `USER.md`, Jarvis offers `MEMORY.md` when space permits.
You can edit, pin or remove entries in **Memory**. Repeated pending suggestions
reuse a review. Automatic suggestions cannot restore deleted entries.

Recognized standalone corrections stay local even in cloud mode. Use **Memory**
directly for private details because unrecognized requests follow your selected
chat mode. Local Hermes loads approved preferences as context. To give a cloud
model that context, use **Review Hermes profile** and select the relevant files
again after changes. The provider receives the previewed contents of each selection.
These preferences guide future answers without training the model or changing
`SOUL.md`.

Pronunciation applies locally to speech and replay in both chat modes. Each
rule matches one whole word, ignoring case. To change it, teach the same word
again and review the edit. To enter it manually, use the exact form
`Pronounce "Cebu" as "Seh boo".` Abbreviated English months next to a day
already expand in speech without a memory entry.

In Settings → Microphone & devices, enable **Hey Jarvis** and optionally **Keep
listening when this browser is in the background**. The second setting is an
explicit microphone opt-in; existing profiles leave it off. It can keep capture
active while another app/tab is focused, but browsers may throttle or suspend
hidden pages. Keep the page open. Locking, disabling wake, page closing/freezing,
manual capture and assistant speech still stop or pause it. This is not an
always-running desktop wake daemon. Graphics still pause in hidden tabs.

System → **Installed applications** searches actual desktop entries. Jarvis can
request launches by name through Hermes. Approval is required by default; the
**Settings → Desktop & terminal permissions** checkbox controls whether installed
apps and exact saved terminal commands can launch without repeated confirmation.
The backend uses fixed `gio launch` arguments, revalidates desktop fingerprints
and strips agent credentials from child environments.

For Kitty, say **“Open Kitty and run fastfetch.”** The installed fastfetch, btop,
htop and nvtop commands are offered on a new installation when available.
Approve the popup, or uncheck **Ask before opening apps or running saved terminal
commands** to preauthorize these launches. Existing pending requests still need
approval. Memory edits, services and other desktop actions keep their approvals.

Add other commands in the same Settings panel: give an exact command a name,
optionally set a home-relative working folder, then click **Save terminal
command**. For example, save `git status --short` as “Project status” with your
project folder, then ask Jarvis to run “Project status.” **Run in Kitty** also
works without inference. Commands run directly, with quoted arguments; shell
operators, variables, shell wrappers and privilege escalation are refused. Jarvis
selects saved IDs and cannot invent arguments or edit this permission setting.
Kitty stays open after the command exits. A successful launch receipt means Kitty
accepted the request, not that the command finished successfully.

These exact, browser-authored commands run as your normal account; they are not
an OS sandbox and can read/write files according to that account's permissions.
Only save commands you trust. The working folder stays inside home; the separate
home-file tools retain their stricter read-only boundary. Saved commands and the
approval choice persist privately in `.runtime/desktop.db`, not `.env`. Removing
a command revokes its old proposals even if an identical command is saved later.

System → **Home files** browses folders, searches filenames and previews UTF-8
text. Paths are relative to your account home, for example `Documents`. Hermes
has the same bounded read-only tools. File editing/deletion, absolute/outside-home
paths, symlinks, hidden/credential files, special files, hardlinks and cross-device
paths are unavailable. Scans and previews have limits; narrow a folder when
results are truncated. Common credential forms are redacted; do not assume every
secret copied into an ordinary document can be detected.

Web conversations that use home-file tools are marked private on the server.
The agent cannot perform internet lookups in that conversation afterward; start
a fresh conversation for online work. This prevents file text/names from becoming
outbound search queries. The file tools grant no root or filesystem write access.

This checkout now has a private, populated `.env` with local ports/endpoints,
speech paths, resource defaults and reused credentials. `npm start` loads it.
Permissions are `600` and Git ignores it. Location/timezone, selected brain and
saved speech-device choice stay in private application settings; browser wake
consent stays in browser preferences. Installed Hermes paths are discovered on
each launch. Jarvis no longer reads or creates `.runtime/login.token`.
The previous `scripts/token.sh` command has been removed. Never put server credentials in frontend `VITE_*` settings.

## How the components work

```text
Browser: React + TypeScript + Vite + R3F/Drei/Postprocessing
  ├─ text / recorded microphone → authenticated FastAPI backend
  ├─ live telemetry / reviewed actions / memory panels
  └─ browser WAV playback → Web Audio analyser → 3D core

Backend → authenticated Hermes API → local Ollama / Qwen
        → optional isolated Hermes AIAgent → selected OpenAI / Claude model
        → resident local Parakeet v3 CPU transcription
        → original JarvisLuxTTS CPU/CUDA worker → short-lived WAV

Hermes → reviewed native jarvis_desktop plugin → backend Linux diagnostics
       → native SOUL.md and USER.md / MEMORY.md
```

For local chats, Hermes owns conversation history and tool execution. The backend sends only the next user turn and the native session ID; it does not feed duplicate transcripts back into the model. The browser never receives the Hermes bearer token or calls Ollama directly.

The launchers discover your installed Hermes source and its current committed Python environment. They reuse it without reinstalling dependencies or changing global identity. Hermes' lazy dependency synchronization is disabled for this shared interpreter. **J.A.R.V.I.S. uses `hermes/runtime/SOUL.md`**, because its `HERMES_HOME` is the dedicated project directory. The version-controlled template is [hermes/SOUL.md](hermes/SOUL.md). A plain global `hermes` command uses your separate global profile; use `bash scripts/hermes.sh cli` for the J.A.R.V.I.S. CLI identity and memory.

The web runtime exposes only the reviewed desktop plugin and `no_mcp`. It can inspect the machine and propose changes. A proposal cannot approve itself: the backend requires an exact, expiring, one-use browser approval. User-service mutations require an explicit service allowlist. Root shell, arbitrary commands and public access are unavailable.

Native memory stays in Hermes' USER.md and MEMORY.md. The application stores review metadata rather than a duplicate memory corpus. Changes retire obsolete chat contexts. Deleting memory does not erase old native transcripts or disk backups; those are never used by this app to recreate deleted knowledge.

The actual native files are `hermes/runtime/SOUL.md`, `hermes/runtime/memories/USER.md`, and `hermes/runtime/memories/MEMORY.md`. Its conversational name is **Jarvis**. Review suggested changes in **Memory**; proposals become saved memories only after approval. `npm start -- --prepare-memory` can prepare empty files and queue private candidates idempotently. It never silently saves them or restores deleted candidates. See [the native profile guide](hermes/README.md).

Hold the microphone button while speaking, then release it to transcribe and send. A focused microphone button also supports holding Space or Enter. Releasing before permission arrives discards the capture; leaving the tab or losing focus cancels it. **Settings → Submit recognized speech automatically** can be disabled to edit the transcript before sending. Both the main microphone and approval popup use this gesture. Approval speech must still match the displayed command and code exactly.

## Internet information and location defaults

Open **Settings → Location & internet** to enable outbound information lookups,
search for a city/town, select **Use this city**, and choose an IANA timezone such
as `Asia/Manila`. The header clock uses this timezone. City/timezone are saved
privately on this computer in `.runtime/online-settings.json`, shared with the
dedicated Hermes plugin. New checkouts start with internet disabled and no city;
your existing approved defaults are preserved. No GPS tracking is used.

Ask Jarvis “What's my location?”, “What's the weather like today?”, “What's the
current USD/PHP exchange rate?”, “What is the NVDA stock price?”, “Find news
headlines about the Philippines”, or “Search the web for …”. These calls still
run through Hermes and the selected local brain. The reviewed plugin wraps the
installed Hermes **DDGS** provider explicitly, so paid-provider autodetection is
not used. It requires `ddgs` in the existing Hermes environment; missing support
returns an error rather than installing packages or changing providers.

Weather comes from [Open-Meteo](https://open-meteo.com/en/docs), a dated model
estimate for the configured city. Currency conversions use
[Frankfurter](https://frankfurter.dev/) daily reference rates; they are not
intraday bank/cash quotes. Stocks use Yahoo Finance's unofficial read endpoint
and report the last regular-market trade timestamp; availability/delays vary.
News is bounded Google News RSS headlines, with publisher links and publication
dates. General search returns source-linked snippets, not full-page research.
Neither headlines nor snippets prove that the article/page has been read.

Queries or city coordinates go to these public information providers. In local chats, inference,
speech, identity and memory stay local. Lookups run on request with bounded
in-memory caching; they do not trigger continuous model inference. Disabling
lookups blocks new provider requests. Settings changes invalidate old results,
including queued/in-flight weather responses. Local time and saved-city queries
remain available offline. Missing/unrelated tool results cannot become a weather
or currency answer; start a fresh conversation and retry if the brain chooses
the wrong tool. Safe source links are visible in chat and survive refresh.

## First-time installation on another checkout

Prerequisites: Linux, Git, Node.js 22+, npm, uv, Python 3.14, Ollama, and the NVIDIA driver. `hyprctl`, `wpctl`, `systemctl` and `journalctl` enable desktop readings. Start from a shell inside your active Hyprland session.

```sh
bash scripts/setup.sh
python3 scripts/runtime.py
```

The second command reports the installed Hermes source/interpreter/version. If Hermes is absent, review and run `bash scripts/install-hermes.sh` to install the pinned official source into this project. No remote shell installer or sudo is used. Existing managed and conventional Hermes environments are supported; explicit `HERMES_SOURCE` and `HERMES_PYTHON` overrides must be supplied together.

Discover your real model tag, then prepare a fresh dedicated profile:

```sh
ollama list
python3 scripts/prepare-profile.py --model 'YOUR_INSTALLED_QWEN_TAG'
```

The helper refuses to overwrite an existing nonempty profile. It replaces the old `scripts/profile.py` name, which collided with Python's standard profiler module.

**Context setup requires explicit approval:** Ollama 0.30.0 ignores per-request `options.num_ctx` on `/v1/chat/completions`. A Hermes context pin alone does not allocate the requested window. The approved setup on this machine uses [hermes/Ollama.Modelfile](hermes/Ollama.Modelfile):

```text
FROM hf.co/HauhauCS/Qwen3.5-4B-Uncensored-HauhauCS-Aggressive:Q4_K_M
PARAMETER num_ctx 64000
```

After reviewing the exact source tag and approving a separate persistent alias:

```sh
npm start -- --configure-model
```

This creates `jarvis-qwen35-4b-64k:latest` using existing layers, backs up and updates only the dedicated Hermes config, and leaves the original model tag intact. It does not modify Ollama's systemd configuration. Do not run it with an unrelated Modelfile or before the base model is installed. Startup/chat preflight requires an explicit local model default of at least 64,000 tokens; the real agent check verifies the loaded allocation too. See [Ollama's context documentation](https://docs.ollama.com/api/openai-compatibility#setting-the-local-context-size).

For speech, the default original checkout is the sibling `../JarvisLuxTTS`, with its own `.venv`. CPU synthesis needs cached LuxTTS/ONNX assets and **openai/whisper-tiny** for the voice reference, even when whisper-base is already installed for its GPU path.

```sh
npm start -- --prepare-voice
npm start -- --prepare-stt
npm run build
npm start
```

Voice preparation reuses cached LuxTTS weights and downloads only the missing reference model into `.runtime/speech-models/hub`. It leaves the external voice repository and environment unchanged. STT preparation installs NumPy/PyAV in the project `.venv`, verifies NVIDIA's official NeMo-Speech.cpp 0.3.0 CPU package and downloads the official 714 MB Q8_0 Parakeet v3 GGUF. Both downloads are pinned by version/revision, size and SHA256. No remote installation script, system package, NeMo/PyTorch stack or global PATH change is needed. These setup commands download model files; runtime transcription and synthesis are local and offline.

Speech recognition uses [NVIDIA Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), by NVIDIA, licensed CC BY 4.0. The model supports 25 European languages including English; Tagalog is not listed. Input containers are decoded to bounded 16 kHz mono audio in memory. A single isolated CPU recognizer is reused for microphone input, wake phrases and spoken confirmations. Browser disconnects and session locking cancel active recognition; recordings are never saved. STT uses CPU so the 6 GB GPU remains available for the brain and selected TTS device.

Local synthetic speech tests measured about **0.7 s** for the first 3.4-second clip and **0.27–0.34 s** for short warm clips, with **757–774 MiB** worker RAM. These are sample timings, not accuracy or latency guarantees. One spoken rejection-number sample produced repeated digits, including with a fresh recognizer; the same clip was correct with the older Whisper provider. Transcripts remain editable, and malformed confirmation codes are rejected. Use popup buttons when recognition is uncertain.

The default is `JARVIS_STT_PROVIDER=parakeet`. If an older `.env` sets a Whisper directory in `JARVIS_STT_MODEL`, remove that override or point it to `.runtime/models/parakeet-tdt-0.6b-v3/parakeet-tdt-0.6b-v3.q8_0.gguf`. The existing Whisper assets are preserved. To explicitly select that already-installed alternative, set `JARVIS_STT_PROVIDER=faster-whisper` and its corresponding model directory, then restart. The application never falls back to another STT model automatically.

CUDA speech requires a CUDA-capable PyTorch installation in the existing voice environment and its cached `openai/whisper-base` reference model. The adapter reuses that cache when present. If it is missing, explicitly prepare it with `npm start -- --prepare-voice-gpu`, then choose NVIDIA GPU in Settings. This setup command downloads weights into the project cache; ordinary speech never downloads anything.

CPU is the initial default; `JARVIS_TTS_DEVICE=cpu` or `cuda` sets the initial device before a browser choice is saved. Settings takes precedence afterwards. GPU loading requires at least 2 GiB free VRAM and limits the PyTorch allocator to 25% of the GPU; CUDA context/library overhead also uses memory. If another AI model fills VRAM, choose CPU. A GPU error leaves text available and does not select another voice.

On this RTX 4050, with the 64K Qwen 2B Q4 model resident, the original GPU path synthesized a 73-character sample in **1.00 s** and a 245-character sample in **1.27 s**, versus **3.00 s / 6.43 s** on warm CPU. Total GPU use during that test was **4185 / 6141 MiB**, leaving **1669 MiB** free. GPU cold initialization took **21.56 s**; CPU preparation took **9.13 s**. Preparation moves this work earlier; it does not make a cold model instantaneous. These are samples under that workload, not guarantees for other brains.

## Configuration and development

Copy `.env.example` to `.env` only when changing defaults. It is a trusted local shell environment file; do not paste untrusted code into it. API secrets and generated audio remain ignored by Git. The dedicated profile must not be redirected to a global home or symlinked identity/memory.

### Changing the brain

For downloaded GGUF files, use the standalone
[GGUF installer](scripts/gguf-installer/README.md). The bundle can be copied to
`../ollama stuff/`; it accepts a file or directory and creates separate J.A.R.V.I.S.
64K tags. The [four installed download variants](scripts/gguf-installer/INSTALLED_MODELS.md)
are available after **Refresh models**; importing them does not switch the brain.

Open **Settings → Brain · local model**. Select an installed Ollama model, then
choose **Use this model**. If its default context is too small, **Prepare 64K tag
and use model** explicitly creates a separate local alias sharing its existing
weights. The original tag and Ollama service settings are preserved. The Local tab
only lists installed models. Models without advertised
tool support or a 64,000-token context limit are refused.

Switching starts a new conversation and retires existing application sessions.
The selection persists privately in `.runtime/model-selection.json`; Hermes still
owns reasoning, tools, SOUL.md and native memory. The browser never calls Ollama.
This is an application selection through Hermes' supported `model`/`provider`
request fields; a separate CLI invocation keeps its profile's configured default.
Metadata checks do not prove hardware performance.

The requested installed Gemma Q4_K_M is now selected through its separate 64K tag.
A real two-tool Hermes run verified the allocated context and CPU/GPU placement;
see [measured results](docs/PHASE_REPORT.md). You can select the existing prepared
Qwen tag again from the same menu.

### Permission popups and spoken confirmation

Pending desktop operations and native memory changes open a popup showing the
exact target, effect or memory diff, rationale, expiry and a short code. Use
**Approve once**, **Reject**, or **Review later**. The header's **Review permissions**
button reopens deferred requests.

Installed apps and saved terminal commands can instead use the explicit desktop
preauthorization setting above. The agent cannot enable it. All other action and
memory proposals continue through this popup.

For keyboard confirmation, enter `approve 4281` or `reject 4281`, using the code
currently displayed. For speech, hold **Hold to speak confirmation**, say the same command, then release
(digits may be spoken individually). A valid
confirmation is handled directly by the authenticated application, never by the
language model. With automatic voice enabled, Jarvis reads each displayed request
once when the current reply has finished. **Read request aloud** repeats it and
**Stop voice** interrupts it. A general “yes” does not
approve anything. Review codes expire after at most two minutes and belong to
one proposal and one paired browser. Existing backend allowlists and one-use
approval checks still apply. Memory changes require a fresh conversation.

### “Hey Jarvis” mode

Enable **Settings → Microphone & devices → Enable “Hey Jarvis” listening** and
allow microphone access. Say **“Hey Jarvis, are you there?”**, or follow the name
with an instruction. The command goes through Hermes and replies use the normal
automatic JarvisLuxTTS pipeline. “Hey Jarvis” alone plays “At your service, sir.” without an inference request or a fabricated conversation turn.
To confirm a visible request hands-free, say **“Hey Jarvis, approve 4281”** with
its current code.

This mode is off by default. While enabled, a visible indicator shows listening,
transcription or pause. Voice activity detection drops silence; bounded speech
clips are transcribed by the selected local CPU Parakeet service and discarded.
Capture stops during transcription, assistant replies, manual recording, locking
and hidden tabs. Turning the setting off releases the microphone. It is phrase
transcription rather than a dedicated instant wake detector: recognition can be
delayed or inaccurate, and speech during transcription is not heard. Voice
confirmation recognizes words; it does not authenticate a speaker. Keep this mode
off around untrusted audio. No cloud speech recognition is used.

```sh
npm run dev
```

Development uses the same single supervisor with Vite on **127.0.0.1:3000**, proxying `/api` to the backend. Production serves both on **127.0.0.1:8787**. Hermes defaults to **8642**, Ollama to **11434**. Application/frontend ports are configurable; match Hermes' configured port to `HERMES_API_URL` when changing it. No service is made public. Optional systemd and Hyprland examples are provided but are not installed or enabled automatically.

After changing the backend port, restart the dedicated gateway too, so its plugin inherits the matching JARVIS_BACKEND_URL. The supervisor's stop command verifies process generation, full invocation, working directory and dedicated home before signalling through a Linux pidfd.

## Verification and practical limits

```sh
npm test
npm run build
npm test -- --agent
npm test -- --memory
npm test -- --hardware
npm test -- --stt
npm test -- --tts-latency --device cpu
npm test -- --tts-latency --device cuda
npm test -- --browser --agent
```

With the reviewed temporary loopback QA browser running, `npm test -- --interactions --speech-latency` uses a private backend to check CPU/GPU switching, persistence, real automatic GPU speech, bounded prefetch, Web Audio analysis, replay and stop. It preserves the main application's speech device and proposals. This does not verify physical speakers or subjective voice quality.

`npm test -- --interactions --parakeet` uses real MediaRecorder with synthetic JarvisLuxTTS speech, Parakeet transcription, editable text, Hermes replies, automatic TTS and wake phrases in an isolated QA backend. `npm test -- --stt --compare` explicitly compares the same synthetic clips with the installed Whisper provider for diagnosis; this does not change the app's provider. Neither test verifies a physical microphone or real-room accuracy.

`npm test -- --interactions --voice-controls` verifies hold/release submission,
late-permission/blur cancellation, held-through-limit completion and approval
recording with real Parakeet. Its 60-second timer is advanced by Playwright;
recorded audio and transcription remain real. `--interactions --greetings` checks
brief greetings/name answers through Hermes and after refresh.
`--interactions --information` checks private QA timezone persistence, real city
search, disabling lookups and a source-linked native Hermes FX answer. QA desktop
mutations are blocked by an isolated executor. These commands require the
reviewed temporary CDP browser described below.

`npm test -- --interactions --terminal` verifies default review, rejection,
browser-only preauthorization persistence, real backend policy, saved command
creation/removal and failed-launch reporting with desktop execution blocked.
`bash -c 'source scripts/common.sh; .venv/bin/python scripts/terminal-agent-check.py'`
checks the original fastfetch prompt through real Hermes tools, then rejects only
its own pending proposals. It never changes policy. With preauthorized launches
enabled, it refuses to run unless you explicitly append `--allow-launch`; that
mode can open Kitty and run the saved fastfetch command.

For direct provider/agent diagnostics, run:

```sh
.venv/bin/python scripts/information-check.py
.venv/bin/python scripts/online-agent-check.py
```

The first uses real information providers. The second exercises native Hermes
calls, including a combined weather/FX turn. Detailed results stay in `.runtime`.

Additional reviewed QA commands:

```sh
npm test -- --interactions --memory-ui
npm test -- --interactions --home-access
npm test -- --interactions --background-wake
.venv/bin/python scripts/access-agent-check.py
```

The first three need the temporary loopback QA Chrome/CDP listener. Memory UI
uses an isolated native profile, home/app UI uses real discovery with mutations
disabled, and background wake uses synthetic microphone speech plus simulated
page visibility. The agent check uses the real running application/Hermes, reads
home metadata, verifies outbound refusal and rejects its own launch proposals
without launching an app. It does not prove an approved GUI launch or physical
microphone/minimized-window behavior.

`--agent` performs a genuine two-tool request through the application and checks actual 64K allocation. `--memory` exercises the installed native memory functions in a disposable profile. Browser QA uses Playwright; provider mocks are not evidence of hardware compatibility.

For reviewed QA with a temporary loopback Chrome/CDP listener on 9223:

```sh
npm test -- --browser --cdp --agent
npm test -- --voice-browser
npm test -- --conversation
node scripts/views-browser-check.mjs
node scripts/processing-browser-check.mjs
node scripts/audio-controls-browser-check.mjs
node scripts/immersive-modes-browser-check.mjs
```

The conversation test records real synthesized speech through a synthetic microphone stream and exercises STT → editable transcript → Hermes → automatic JarvisLuxTTS playback. It does not prove a physical microphone or speakers work. Stop the temporary QA browser afterwards; CDP is not part of normal startup.

The views check uses live map/news/stock providers and a simulated wake transcript
to verify rendering and layout. The processing check plays the actual local loop
clip but uses chat/TTS fixtures to check cancellation and silence before playback;
it does not validate a speech model or physical speakers.
The audio-controls check uses simulated capture/transcripts and speech to verify
independent voice/mic mute, delayed-reply handling, persistence and capture release.
The immersive-modes check uses simulated VAD/STT/chat to verify both modes, the
wake timeout, conditional edge lighting and a scrollable 90-paragraph conversation
at desktop and phone sizes. It does not establish physical wake-word accuracy.

Measured 64K model footprint: about **6.24 GB**, including **3.77 GB VRAM**, with **40%/60% CPU/GPU** placement on the RTX 4050 6 GB. Earlier full two-tool turns took 30.5 seconds, increasing to 45.2 seconds during concurrent CPU speech work. These are measurements, not latency guarantees. Short replies reduce generated tokens; they do not remove the model/context allocation. Headless WebGL tests do not establish physical GPU frame rates. Treat live telemetry cards as the authoritative readings: a small model can still misstate or overinterpret tool output.

See [architecture](docs/ARCHITECTURE.md), [security](docs/SECURITY.md), [troubleshooting](docs/TROUBLESHOOTING.md), and [phase evidence](docs/PHASE_REPORT.md). Local milestone commits use `bash scripts/git.sh` because this workspace's original `.git` mount is read-only. No unavailable starter project is claimed to have been migrated.

Additional checks with the reviewed temporary Chrome listener running:

```bash
npm test -- --interactions          # model selector and typed popup rejection
npm test -- --interactions --voice  # real TTS/STT, spoken rejection and wake phrase
npm test -- --firefox-chat --zen --motion --skip-wire --voice-on-only
```

The interaction check uses a temporary backend, local browser sign-in and review
database on a random loopback port; its proposals never appear in the ordinary
application session. It uses the already installed Gemma model and can create its
separate alias if needed; run it only when that change is wanted. It rejects its
desktop proposals without execution. Voice input is synthetic;
the providers and browser recording/playback are real. The Zen check requires an
installed Zen binary and geckodriver and uses its own temporary browser profile.
