# JARVIS 7 for Windows

Extract the ZIP and double-click `Launch-JARVIS.cmd`. Python 3.11 with Tkinter is required. This build can share the organizer database from JARVIS 6.

## Voice and headset setup

From PowerShell in the extracted folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "SpeechRecognition[audio,pocketsphinx]" pyttsx3 psutil
```

1. In **Windows Settings → System → Sound**, select your headset under **Input** and **Output**. An AUX headset microphone needs a compatible headset jack or adapter and must appear as a Windows input.
2. Run `.\Launch-JARVIS.cmd --list-mics` to see the input indices. Run `.\Launch-JARVIS.cmd --mic-on --microphone 2`, substituting your index. Omit `--microphone 2` to use the Windows default input.
3. Say **“Hey Jarvis”** and wait for the spoken reply. Say one command within 15 seconds, or say the whole sequence together, such as **“Hey Jarvis, open Calculator.”** “Jarvis” also works. Add `--wake "computer listen"` to register another phrase. Say **“stop listening”** to pause, or use the microphone button to turn it back on.

Replies are spoken by default. Enable `--show-replies` for a transcript. The app uses pyttsx3 or Windows speech synthesis. If audio fails, JARVIS shows an error and the reply in the window. It needs a Windows speech voice and working audio output. The microphone is off at launch unless you pass `--mic-on`. Recognition is English and local by default, with limited vocabulary and accuracy. Optional `--online-voice` sends captured phrases to Google for transcription, including phrases checked for the wake words. A wake phrase is a command trigger, not speaker authentication.

## Apps, websites, and answers

- **“Open app Microsoft Word”** uses the exact name in your Windows Start menu. The **“Open [name]”** form also works. JARVIS asks for a more specific name when a match is ambiguous. Opening apps is broadly supported. Controlling their internal features requires an app-specific skill.
- **“Open website example dot com”** opens an HTTP or HTTPS address in your browser. Paste a full URL for a path or query, or say **“search for [topic]”** to open browser search results. You handle sign-ins, forms and navigation.
- **“Open ChatGPT”** and **“Open Claude”** launch their sites and can use your existing browser sessions. **“Ask ChatGPT [question]”** and **“Ask Claude [question]”** request spoken answers through separate developer APIs. They require access, an API key and an available model ID. A browser subscription alone does not configure the API.
- For ChatGPT, set `OPENAI_API_KEY` and `JARVIS_OPENAI_MODEL` in the environment of the process that launches JARVIS. For Claude, set `ANTHROPIC_API_KEY` and `JARVIS_CLAUDE_MODEL`. Use the provider's own setup guide and keep keys out of the source files and chat messages.
- Questions without a named cloud provider go to local Ollama when installed and running with `llama3.2`. Use browser search for current information and verify important answers. Cloud requests send the question to the named provider. Model replies are read aloud and cannot trigger Windows, browser, or SolidWorks actions.

[OpenAI Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) · [Claude Messages API](https://platform.claude.com/docs/en/api/messages/create)

## SolidWorks

Install the optional bridge in the same environment:

```powershell
.\.venv\Scripts\python.exe -m pip install pywin32
```

Open desktop SolidWorks using the same account and privilege level as JARVIS. Set a default part template. Try these explicit commands:

| Command | Result |
| --- | --- |
| “SolidWorks box 40 by 25 by 10” | New unsaved part with a rectangular sketch and a boss extrusion |
| “SolidWorks cylinder 20 by 50” | New unsaved part with a circular sketch and a boss extrusion |
| “SolidWorks gestures on” | Enable pinch-and-move rotation for the current viewport |
| “SolidWorks gestures off” | Disable viewport rotation |

Dimensions are millimeters. The box uses width, height, and extrusion depth. The cylinder uses diameter and extrusion depth. You decide when and where to save. Pinch rotation changes the view. Moving components in an assembly and building arbitrary CAD designs require additional skills.

[SolidWorks viewport API](https://help.solidworks.com/2021/english/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.IModelView~RotateAboutCenter.html)

## Camera and projection

```powershell
.\.venv\Scripts\python.exe -m pip install mediapipe opencv-contrib-python
```

Download the recommended `gesture_recognizer.task` from [Google AI Edge](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer#models) and place it beside `jarvis.py`. Click **Camera**, say **“camera on”**, or explicitly enable SolidWorks gestures. Try **--camera 1** if your external webcam isn't camera 0. Frames are processed locally. In SolidWorks rotation mode, pinch your thumb and index finger together and move your hand. Release the pinch to stop rotating. Outside rotation mode, hold an open palm for projection, a closed fist to close it, two fingers in a V for system status, or a thumbs-up for tasks.

Say **“projection on”** to open the animated full-screen HUD, and press **Esc** to close it. For an external projector in extended display mode, position the window using a flag such as `--projector +1920+0`, then maximize it. The same organizer commands, timers and system status from JARVIS 6 are available. Say **“show commands”** for the voice help.
