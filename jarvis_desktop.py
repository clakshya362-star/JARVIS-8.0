"""Explicit Windows, assistant-provider, and SolidWorks commands."""
import json
import math
import os
import re
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

CHAT_SITES = {"chatgpt": "https://chatgpt.com/", "claude": "https://claude.ai/"}
SAPI_COMMAND = (
    "$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech; "
    "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "try { $voice.Speak($env:JARVIS_SPEECH_TEXT) } finally { $voice.Dispose() }"
)


def powershell(script, **kwargs):
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        creationflags=subprocess.CREATE_NO_WINDOW, check=True, **kwargs,
    )


def windows_speak(message):
    for start in range(0, len(message), 8000):
        child_env = {**os.environ, "JARVIS_SPEECH_TEXT": message[start:start + 8000]}
        powershell(SAPI_COMMAND, env=child_env, capture_output=True, timeout=180)


def installed_apps():
    result = powershell(
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress",
        capture_output=True, timeout=15,
    )
    entries = json.loads(result.stdout.decode("utf-8-sig").strip() or "[]")
    return [entries] if isinstance(entries, dict) else entries


def app_target(entries, requested):
    name = requested.casefold().strip()
    matches = [entry for entry in entries if entry["Name"].casefold() == name]
    if len(matches) != 1:
        suggestions = [entry["Name"] for entry in entries if name in entry["Name"].casefold()]
        if suggestions:
            raise ValueError("Say the exact Start menu app name. Matches: " + ", ".join(suggestions[:6]))
        raise ValueError(f"I couldn't find {requested} in the Windows Start menu.")
    return "shell:AppsFolder\\" + matches[0]["AppID"]


def website_url(value):
    value = re.sub(r"\s+dot\s+", ".", value.strip(), flags=re.I)
    if "://" not in value:
        value = "https://" + value
    parsed = urlsplit(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username or parsed.password or "\\" in value
            or any(char.isspace() or ord(char) < 32 for char in value)):
        raise ValueError("Say a web address such as example dot com.")
    return value


def ask_cloud(provider, question, opener=urlopen):
    if provider == "chatgpt":
        key = os.environ.get("OPENAI_API_KEY")
        model = os.environ.get("JARVIS_OPENAI_MODEL")
        url = "https://api.openai.com/v1/responses"
        body = {"model": model, "input": question, "max_output_tokens": 450, "store": False,
                "instructions": "Give a concise spoken answer. State uncertainty when appropriate."}
        headers = {"Authorization": f"Bearer {key}"}
        setup = "OPENAI_API_KEY and JARVIS_OPENAI_MODEL"
    else:
        key = os.environ.get("ANTHROPIC_API_KEY")
        model = os.environ.get("JARVIS_CLAUDE_MODEL")
        url = "https://api.anthropic.com/v1/messages"
        body = {"model": model, "max_tokens": 450, "messages": [{"role": "user", "content": question}],
                "system": "Give a concise spoken answer. State uncertainty when appropriate."}
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        setup = "ANTHROPIC_API_KEY and JARVIS_CLAUDE_MODEL"
    if not key or not model:
        raise ValueError(f"Set {setup} to enable spoken answers from {provider}.")
    request = Request(url, data=json.dumps(body).encode(),
                      headers={**headers, "Content-Type": "application/json"})
    try:
        with opener(request, timeout=45) as response:
            result = json.load(response)
    except HTTPError as error:
        raise ValueError(f"{provider} returned HTTP {error.code}. Check provider access and settings.") from None
    if provider == "chatgpt":
        answer = [item.get("text") or item.get("refusal", "")
                  for message in result.get("output", []) if message.get("type") == "message"
                  for item in message.get("content", [])]
    else:
        answer = [item["text"] for item in result.get("content", []) if item.get("type") == "text"]
    return " ".join(filter(None, answer)).strip() or f"{provider} returned no spoken answer."


def solidworks_app():
    try:
        from win32com.client import GetActiveObject
        return GetActiveObject("SldWorks.Application")
    except ImportError:
        raise ValueError("Install pywin32 to control SolidWorks.") from None
    except Exception:
        raise ValueError("Start desktop SolidWorks and use the same Windows permission level as JARVIS.") from None


def part_features(part):
    feature = part.FirstFeature
    while feature is not None:
        yield feature
        feature = feature.GetNextFeature


def new_solid(shape, dimensions):
    if shape not in ("box", "cylinder", "hexagon", "triangle") or len(dimensions) != (3 if shape == "box" else 2):
        raise ValueError("Unsupported shape or dimension count.")
    if not all(math.isfinite(value) and 0 < value <= 10000 for value in dimensions):
        raise ValueError("Enter dimensions greater than zero and up to ten thousand millimeters.")
    sizes = [value / 1000 for value in dimensions]
    app = solidworks_app()
    template = app.GetDocumentTemplate(1, "", 0, 0.0, 0.0)
    if not template:
        raise ValueError("Set a default part template in SolidWorks.")
    part = app.NewDocument(template, 0, 0.0, 0.0)
    if part is None:
        raise ValueError("SolidWorks needs a working default part template.")
    existing_sketches = set()
    plane = None
    for feature in part_features(part):
        kind = feature.GetTypeName2
        if kind == "ProfileFeature":
            existing_sketches.add(feature.Name)
        elif kind == "RefPlane" and plane is None:
            plane = feature
    if plane is None or not plane.Select2(False, 0):
        raise ValueError("The new part template needs a selectable reference plane.")
    sketch = part.SketchManager
    sketch.InsertSketch(True)
    if shape == "box":
        x, y, depth = sizes
        sketch.CreateCornerRectangle(-x / 2, -y / 2, 0, x / 2, y / 2, 0)
    elif shape == "cylinder":
        diameter, depth = sizes
        sketch.CreateCircleByRadius(0, 0, 0, diameter / 2)
    else:
        diameter, depth = sizes
        count = {"hexagon": 6, "triangle": 3}[shape]
        points = [(diameter/2*math.cos(2*math.pi*i/count),
                   diameter/2*math.sin(2*math.pi*i/count)) for i in range(count)]
        for i, (x,y) in enumerate(points):
            a,b = points[(i+1)%count]
            sketch.CreateLine(x,y,0,a,b,0)
    sketch.InsertSketch(True)
    profiles = [feature for feature in part_features(part)
                if feature.GetTypeName2 == "ProfileFeature"
                and feature.Name not in existing_sketches]
    if len(profiles) != 1 or not profiles[0].Select2(False, 0):
        raise ValueError("SolidWorks created a new part but could not select its profile sketch.")
    extrusion = part.FeatureManager.FeatureExtrusion2(
        True, False, False, 0, 0, depth, 0, False, False, False, False,
        0.0, 0.0, False, False, False, False, True, True, True, 0, 0.0, False,
    )
    if extrusion is None:
        raise ValueError("SolidWorks could not extrude the profile in the new part.")
    part.ViewZoomtofit2()
    return f"Created a new unsaved {shape} in SolidWorks."


class PinchMotion:
    def __init__(self):
        self.point = None

    def update(self, landmarks, width, height):
        if not landmarks:
            self.point = None
            return None
        wrist, thumb, finger, palm = (landmarks[i] for i in (0, 4, 8, 9))
        scale = math.hypot((wrist.x - palm.x) * width, (wrist.y - palm.y) * height)
        gap = math.hypot((finger.x - thumb.x) * width, (finger.y - thumb.y) * height)
        previous = self.point
        threshold = 0.45 if previous else 0.33
        if scale < 12 or gap > scale * threshold:
            self.point = None
            return None
        self.point = ((thumb.x + finger.x) / 2, (thumb.y + finger.y) / 2)
        if previous is None:
            return None
        dx, dy = self.point[0] - previous[0], self.point[1] - previous[1]
        if 0.002 < max(abs(dx), abs(dy)) < 0.12:
            return dx, dy
        return None

def cad_view(view):
    part = solidworks_app().ActiveDoc
    if part is None:
        raise ValueError("Open a SolidWorks document first.")
    if view == "fit":
        part.ViewZoomtofit2()
    else:
        names = {"front": ("*Front",1), "top": ("*Top",3),
                 "right": ("*Right",4), "isometric": ("*Isometric",7)}
        name, number = names[view]
        part.ShowNamedView2(name, number)
    return "Requested " + view + " view."

def cad_inspect():
    part = solidworks_app().ActiveDoc
    if part is None:
        raise ValueError("Open a SolidWorks document first.")
    features = [str(f.Name) + " (" + str(f.GetTypeName2) + ")" for f in part_features(part)]
    return "Feature tree: " + "; ".join(features[:30]) + (". More features exist." if len(features)>30 else ".")
