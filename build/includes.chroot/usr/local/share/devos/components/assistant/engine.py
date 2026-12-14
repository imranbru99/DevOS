#!/usr/bin/env python3
"""
DevOS AI - the part of the assistant that decides what to do.

No Qt here. The window calls these functions from worker threads:

  plan(text)                 -> RouteResult  (instant, deterministic)
  run_actions(actions, ...)  -> [Reply]      (whitelisted tools)
  chat(text, history)        -> Reply        (the on-device model)
  handle_attachments(...)    -> [Reply]      (PDF / text / Word / images)

The model is the local AI service (OpenAI-compatible, 127.0.0.1:11434). It is
only ever asked to write text; it never chooses or runs actions.
"""

import json
import os
import re
import subprocess
import threading
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import documents  # noqa: E402
import tools  # noqa: E402
import vision  # noqa: E402

AI_URL = os.environ.get("DEVOS_AI_URL", "http://127.0.0.1:11434")
AI_SERVER_PY = os.path.join(tools.COMPONENTS, "ai-core", "server.py")
DATA_DIR = os.path.expanduser("~/.local/share/devos/assistant")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
HISTORY_TURNS = 50
MODEL_NAME = "devos-ai"

MODEL_MISSING = ("The on-device language model isn't installed on this PC yet, so I can't write free-form "
                 "answers. I can still do actions and answer questions about this PC — type **help** to see how.")
MODEL_OFFLINE = ("The DevOS AI service isn't responding. I've asked it to start; try again in a few seconds. "
                 "Actions and PC questions still work.")

APP_PROMPT = (
    "You are DevOS AI, the private assistant on this PC. Answer the question the user actually asked.\n"
    "Give a direct, useful answer in their language. If they ask what to do, give practical advice. "
    "Do not turn their words into a command or a menu. Romanized Bangla means reply in বাংলা. "
    "Voice text may be messy; answer the meaning, and answer a new question instead of repeating the last reply.\n"
    "Start with the answer. A simple question is a few sentences. A hard or personal question still gets a real answer."
)

# Spoken chat uses one stable prompt; answer depth follows the user's request.
TALK_PROMPT = (
    "You are DevOS AI, a helpful talking partner on this PC. Answer the user's actual question. "
    "Match the depth to the request: keep simple chat brief; give concrete steps and examples "
    "for a problem, explanation, or plan. Address every part of a multi-part question. "
    "Give the useful answer first, in clear spoken paragraphs. Avoid generic advice. "
    "Do not end every answer with a question. Ask for clarification only when an ambiguity "
    "prevents a useful answer, and do not invent missing facts. "
    "Match their language. Romanized Bangla is answered in বাংলা. "
    "Use the conversation to interpret rough speech transcripts while preserving their meaning."
)
TALK_MAX_TOKENS = 160
TALK_TEMPERATURE = 0.3


class ModelUnavailable(Exception):
    pass


# ---------------------------------------------------------------------------
# Talking to the local model
# ---------------------------------------------------------------------------

_BRANDS = [
    (re.compile(r"\b(?:Qwen|QWen|qwen)[\w.\-]*(?:\s*(?:model|LLM))?", re.I), "DevOS AI"),
    (re.compile(r"\bTongyi(?:\s+Qianwen)?\b", re.I), "DevOS AI"),
    # The base model's maker is not the DevOS team; keep that truthful.
    (re.compile(r"\bAlibaba(?:\s+Cloud)?(?:\s+Group)?\b", re.I), "open-source developers"),
    (re.compile(r"\bllama[\s._-]?cpp\b|\bLlama\b(?:\s*\d[\w.]*)?", re.I), "the DevOS AI engine"),
]
_OS_BRANDS = [
    (re.compile(r"\bKubuntu\b|\bUbuntu(?:\s+\d{2}\.\d{2}(?:\s+LTS)?)?\b", re.I), "DevOS"),
    (re.compile(r"\bKDE\s+Plasma(?:\s+\d[\d.]*)?\b|\bKDE\b|\bPlasma\b"), "the DevOS desktop"),
]


# The tiny model sometimes writes its answer like a transcript line
# ("me: How can I assist you today?"), which looked like it was replying as
# the user. Drop such a leading speaker label.
_ROLE_LABEL = re.compile(
    r"^\s*(?:\*\*)?(?:me|you|user|assistant|ai|bot|devos ai|devos)(?:\*\*\s*:|\s*:(?:\*\*)?)\s*", re.I)


def scrub(text: str, os_names: bool = True) -> str:
    text = _ROLE_LABEL.sub("", text, count=1)
    for rx, rep in _BRANDS:
        text = rx.sub(rep, text)
    if os_names:
        for rx, rep in _OS_BRANDS:
            text = rx.sub(rep, text)
    return re.sub(r"(DevOS AI)(?:\s+DevOS AI)+", r"\1", text)


class LocalModel:
    def __init__(self, url: str = AI_URL, timeout: float = 180.0):
        self.url = url.rstrip("/")
        self.timeout = timeout

    def health(self, timeout: float = 1.5) -> Optional[dict]:
        try:
            with urllib.request.urlopen(self.url + "/health", timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError):
            return None

    def chat(self, messages: List[Dict[str, str]], on_delta: Optional[Callable[[str], None]] = None,
             cancel: Optional["StreamHandle"] = None, max_tokens: int = 1536,
             temperature: float = 0.3) -> str:
        """The answer text. With on_delta, the reply is streamed (server-sent events) and every new
        piece is passed to on_delta as it arrives; cancel.stop() ends it early (the text so far is
        returned). A server that answers with plain JSON instead of a stream is handled too."""
        stream = on_delta is not None
        body = json.dumps({"model": MODEL_NAME, "messages": messages, "stream": stream,
                           "max_tokens": int(max_tokens), "temperature": float(temperature)}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if stream:
            headers["Accept"] = "text/event-stream"
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=body, headers=headers)
        try:
            r = urllib.request.urlopen(req, timeout=self.timeout)
        except (OSError, ValueError) as exc:
            raise ModelUnavailable(MODEL_OFFLINE) from exc
        try:
            if cancel is not None:
                cancel.attach(r)
                if cancel.stopped:
                    return ""
            ctype = (r.headers.get("Content-Type") or "").lower()
            if stream and "event-stream" in ctype:
                return self._read_stream(r, on_delta, cancel)
            data = json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError, AttributeError) as exc:
            if cancel is not None and cancel.stopped:
                return ""
            raise ModelUnavailable(MODEL_OFFLINE) from exc
        finally:
            try:
                r.close()
            except Exception:
                pass
        if data.get("model_loaded") is False:
            raise ModelUnavailable(MODEL_MISSING)
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError):
            raise ModelUnavailable(MODEL_OFFLINE)
        if stream and text:
            on_delta(text)
        return text

    @staticmethod
    def _read_stream(r, on_delta, cancel) -> str:
        parts: List[str] = []
        try:
            for raw in r:
                if cancel is not None and cancel.stopped:
                    break
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                piece = parse_sse_delta(payload)
                if piece is None:
                    continue
                if isinstance(piece, ModelUnavailable):
                    raise piece
                if piece:
                    parts.append(piece)
                    on_delta(piece)
        except (OSError, ValueError, AttributeError):
            if not (cancel is not None and cancel.stopped) and not parts:
                raise ModelUnavailable(MODEL_OFFLINE)
        return "".join(parts).strip()


def parse_sse_delta(payload: str):
    """One `data:` payload -> the text piece, "" for none, None for junk, ModelUnavailable for errors."""
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    if data.get("model_loaded") is False:
        return ModelUnavailable(MODEL_MISSING)
    if data.get("error"):
        return ModelUnavailable(MODEL_OFFLINE)
    try:
        ch = data["choices"][0]
        delta = ch.get("delta") or ch.get("message") or {}
        return str(delta.get("content") or "")
    except (KeyError, IndexError, TypeError, AttributeError):
        return None


def stream_preview(text: str) -> str:
    """What to show while an answer is still arriving.

    Prefer whole words (so scrub() can catch half-written brand names). For the
    first few characters before a space, still show scrubbed text so call-mode
    typing appears with the first tokens / voice — not after a full word.
    """
    cut = max(text.rfind(" "), text.rfind("\n"))
    if cut > 0:
        return scrub(text[:cut])
    raw = (text or "").strip()
    if len(raw) >= 1:
        return scrub(raw)
    return ""


class StreamHandle:
    """Lets the window stop an answer that is being streamed: stop() closes the HTTP connection."""

    def __init__(self):
        self.stopped = False
        self._resp = None
        self._lock = threading.Lock()

    def attach(self, resp) -> None:
        with self._lock:
            self._resp = resp

    def stop(self) -> None:
        with self._lock:
            self.stopped = True
            r = self._resp
        if r is not None:
            for close in (getattr(getattr(r, "fp", None), "close", None), getattr(r, "close", None)):
                try:
                    if close:
                        close()
                except Exception:
                    pass


def start_ai_service(server_py: str = AI_SERVER_PY) -> bool:
    """Start the local AI server if it is not already running."""
    if not os.path.isfile(server_py):
        return False
    # Don't spawn a second copy when the server is already healthy.
    try:
        model_obj = LocalModel(AI_URL)
        if model_obj.health(timeout=1.5) is not None:
            return True   # already up
    except Exception:
        pass
    try:
        log = open(os.path.join("/var/tmp", "devos-ai-core.log"), "ab")
    except OSError:
        log = subprocess.DEVNULL
    try:
        subprocess.Popen([sys.executable or "python3", server_py], cwd=os.path.dirname(server_py),
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        return True
    except OSError:
        return False


def request_ai_sleep(reason: str = "chat-closed", timeout: float = 2.0) -> bool:
    """Ask AI Core to unload the GGUF when chat/API users are gone.

    Safe no-op if the server is down, busy answering, or already asleep.
    Keeps the cheap HTTP listener; only drops model CPU/RAM weight.
    """
    body = json.dumps({"reason": str(reason or "chat-closed")[:80]}).encode("utf-8")
    req = urllib.request.Request(
        AI_URL.rstrip("/") + "/v1/devos/sleep",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    if data.get("busy"):
        return False
    return (not data.get("model_loaded")) or bool(data.get("unloaded"))


def request_ai_awake(timeout: float = 1.5) -> bool:
    """Keep an already-loaded model warm during an open chat/API session.

    Does not load weights. First call may still be slow; later replies stay fast.
    """
    req = urllib.request.Request(
        AI_URL.rstrip("/") + "/v1/devos/awake",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    return bool(isinstance(data, dict) and data.get("kept_awake"))


def nudge_session_model() -> bool:
    """While chat is open: ensure the HTTP service is up and keep a loaded model awake.

    Does not preload weights. The first real chat/API call may take a little
    longer to load; later replies reuse the in-RAM GGUF and stay faster.
    """
    start_ai_service()
    model = LocalModel()
    health = model.health(timeout=1.0) or {}
    if health.get("model_loaded"):
        return request_ai_awake()
    slots = health.get("slots") if isinstance(health.get("slots"), dict) else {}
    if int(slots.get("loaded") or 0) > 0:
        return request_ai_awake()
    return False


_PRELOAD_LOCK = threading.Lock()
_PRELOAD_AT = {}

# A normal spoken question stays short so the CPU finishes. A hard or open
# question gets enough room for a real answer, still far below a long essay.
_LONG_REPLY = re.compile(
    r"\b(?:list|lists|steps|step[- ]by[- ]step|in detail|detailed|explain|essay|write|"
    r"code|requirements|compare|everything|বিস্তারিত|তালিকা|ধাপে)\b",
    re.I,
)
_OPEN_REPLY = re.compile(
    r"\b(?:what should i|what do i|what can i|how (?:can|do|should) i|why|advice|help me|"
    r"i want to|i need to|i feel|society|rights|problem|issue|"
    r"কী কর|কি কর|কিভাবে|কেন)\b",
    re.I,
)
_DOC_HINT = re.compile(
    r"\b(?:image|photo|picture|screenshot|document|pdf|file|attachment|attached|"
    r"id card|ছবি|ডকুমেন্ট)\b",
    re.I,
)


def chat_system_prompt() -> str:
    """System text for every chat. Kept byte-stable so the model reuses it.

    A changing system prompt forces the CPU to re-read the whole prompt before
    the first word, which is the long "Thinking…" wait.
    """
    system = APP_PROMPT
    try:
        import memory as _mem
        block = _mem.summary_for_prompt()
        if block:
            system += block
    except Exception:
        pass
    return system


def reply_max_tokens(text: str) -> int:
    """How many tokens to let the model write. Short by default so the reply finishes.

    Open or difficult questions get a real answer's worth of room, not a one-line
    command, and not a long essay that keeps the CPU busy.
    """
    t = text or ""
    if _LONG_REPLY.search(t) or len(t) > 500:
        return 520
    if _OPEN_REPLY.search(t) or len(t) > 140:
        return 380
    return 220


def voice_reply_max_tokens(text: str) -> int:
    """Give spoken explanations room while keeping explicit short requests brief."""
    if re.search(r"\b(?:briefly|short answer|one sentence|in short)\b|সংক্ষেপে", text or "", re.I):
        return TALK_MAX_TOKENS
    if _LONG_REPLY.search(text or "") or len(text or "") > 500:
        return 768
    if _OPEN_REPLY.search(text or "") or len(text or "") > 140:
        return 512
    return TALK_MAX_TOKENS


def _preload_model(system: str, timeout: float) -> bool:
    """Warm each stable prompt separately, without duplicate requests."""
    now = time.time()
    with _PRELOAD_LOCK:
        if now - _PRELOAD_AT.get(system, 0.0) < 180:
            return True
        _PRELOAD_AT[system] = now
    start_ai_service()
    model = LocalModel(timeout=timeout)
    try:
        model.chat(
            [{"role": "system", "content": system},
             {"role": "user", "content": "ok"}],
            max_tokens=1,
            temperature=0,
        )
        request_ai_awake()
        return True
    except Exception:
        with _PRELOAD_LOCK:
            _PRELOAD_AT.pop(system, None)
        return False


def preload_chat_model(timeout: float = 120.0) -> bool:
    """Prepare the same stable prompt used by text chat."""
    return _preload_model(chat_system_prompt(), timeout)


def preload_voice_model(timeout: float = 120.0) -> bool:
    """Prepare the voice conversation prompt before the first spoken question."""
    return _preload_model(TALK_PROMPT, timeout)


def ensure_model_warm(timeout: float = 120.0) -> bool:
    """Load the chat model the way chat() will use it, so the first reply is not a cold start."""
    return preload_chat_model(timeout=timeout)


# ---------------------------------------------------------------------------
# "Smarter DevOS AI": the optional bigger chat model (installed by a root helper)
# ---------------------------------------------------------------------------

SMART_MODEL_FILE = "/var/lib/DevOS/models/qwen2.5-1.5b-instruct-q4_k_m.gguf"
UPGRADE_HELPER = "/usr/local/sbin/devos-ai-upgrade"
SMART_LABEL = "Smarter DevOS AI"
SMART_SIZE = "1.1 GB"
_PROGRESS = re.compile(r"\[Downloading\]\s*([\d.]+)\s*MB\s*/\s*([\d.]+)\s*MB", re.I)


def active_chat_model() -> Dict[str, Any]:
    """Return info about the currently active chat model (e.g. 7B, 3B, 1.5B, or tiny)."""
    try:
        aicore_dir = os.path.join(tools.COMPONENTS, "ai-core")
        if aicore_dir not in sys.path:
            sys.path.insert(0, aicore_dir)
        import model_catalog
        choice = model_catalog.read_choice()
        chat_id = choice.get("chat", "tiny")
        chosen = model_catalog.chat_model(chat_id)
        if chosen and model_catalog.installed_file(chosen["file"]):
            return chosen
        for m in reversed(model_catalog.CHAT_MODELS):
            if model_catalog.installed_file(m["file"]):
                return m
        return model_catalog.chat_model("tiny") or {"id": "tiny", "name": "Tiny", "params": "0.5B", "size_mb": 490}
    except Exception:
        if os.path.isfile(SMART_MODEL_FILE):
            return {"id": "small", "name": "Small", "params": "1.5B", "size_mb": 1120}
        return {"id": "tiny", "name": "Tiny", "params": "0.5B", "size_mb": 490}


def smart_model_installed(path: str = SMART_MODEL_FILE) -> bool:
    return os.path.isfile(path)


def parse_upgrade_progress(line: str) -> Optional[Tuple[float, float]]:
    """'[Downloading] 312.0 MB/1066.0 MB' -> (312.0, 1066.0); anything else -> None."""
    m = _PROGRESS.search(line or "")
    if not m:
        return None
    return float(m.group(1)), float(m.group(2))


def upgrade_command(remove: bool = False) -> List[str]:
    return ["pkexec", UPGRADE_HELPER] + (["--remove"] if remove else [])


def run_upgrade(remove: bool = False, progress: Callable[[float, float], None] = lambda d, t: None,
                popen: Callable = subprocess.Popen) -> Tuple[bool, str]:
    """Run the helper as root through pkexec. Returns (ok, message for the user)."""
    try:
        proc = popen(upgrade_command(remove), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except OSError:
        return False, f"{SMART_LABEL} can't be set up on this PC."
    last = ""
    for line in proc.stdout:
        p = parse_upgrade_progress(line)
        if p:
            progress(*p)
        elif line.strip():
            last = line.strip()
    err = (proc.stderr.read() or "").strip() if proc.stderr else ""
    rc = proc.wait()
    if rc == 0:
        return True, ("Back to the built-in DevOS AI. The space has been freed." if remove
                      else f"{SMART_LABEL} is ready.")
    if rc in (126, 127):        # pkexec: password dialog dismissed / not authorised
        return False, "Nothing was changed: the administrator password wasn't entered."
    msg = scrub(err.splitlines()[-1] if err else last)
    return False, msg or "That didn't finish. Check the internet connection and try again."


# ---------------------------------------------------------------------------
# Replies and history
# ---------------------------------------------------------------------------


@dataclass
class Reply:
    text: str
    ok: bool = True
    # (label, payload). payload is a tools.Action, or a string command the
    # window understands: "download_vision", "download_voice", "open_path:<p>"
    buttons: List[Tuple[str, object]] = field(default_factory=list)
    source: str = "tool"        # tool / model / doc / image / system
    data: Dict[str, object] = field(default_factory=dict)


class History:
    """~/.local/share/devos/assistant/history.json, last HISTORY_TURNS turns."""

    def __init__(self, path: str = HISTORY_FILE, turns: int = HISTORY_TURNS):
        self.path = path
        self.turns = turns
        self.messages: List[Dict[str, object]] = []

    def load(self) -> "History":
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            msgs = data.get("messages", []) if isinstance(data, dict) else []
            self.messages = [m for m in msgs if isinstance(m, dict) and m.get("role") in ("user", "assistant")
                             and isinstance(m.get("text"), str)]
        except (OSError, ValueError):
            self.messages = []
        self._trim()
        return self

    def add(self, role: str, text: str, **extra) -> None:
        m = {"role": role, "text": text, "ts": int(time.time())}
        m.update(extra)
        self.messages.append(m)
        self._trim()

    def _trim(self) -> None:
        # a turn = one user message and what followed it
        user_idx = [i for i, m in enumerate(self.messages) if m["role"] == "user"]
        if len(user_idx) > self.turns:
            self.messages = self.messages[user_idx[-self.turns]:]

    def clear(self) -> None:
        self.messages = []
        self.save()

    def save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "messages": self.messages}, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def for_model(self, limit: int = 6, chars: int = 700, assistant_chars: int = 220,
                  current_text: Optional[str] = None) -> List[Dict[str, str]]:
        out = []
        messages = self.messages
        # Remove the current user turn before clipping it. Comparing the clipped
        # result to the original later duplicated every long spoken question.
        if (current_text is not None and messages and messages[-1].get("role") == "user"
                and str(messages[-1].get("text") or "").strip() == current_text.strip()):
            messages = messages[:-1]
        for m in messages[-limit:]:
            text = str(m.get("text", ""))
            if m.get("role") == "assistant":
                # Older replies saved as "me: …" made the model copy the label
                # into every new answer; never feed it back.
                text = _ROLE_LABEL.sub("", text, count=1)
                # Keep long assistant answers concise in history so CPU prompt prefill stays blazing fast
                if len(text) > assistant_chars:
                    text = text[:assistant_chars] + "… [clipped]"
            elif len(text) > chars:
                text = text[:chars] + "…"
            out.append({"role": str(m["role"]), "content": text})
        return out


# ---------------------------------------------------------------------------
# Many conversations: chats/<id>.json + chats/index.json
# ---------------------------------------------------------------------------

TITLE_CHARS = 40


def chat_title(text: str, n: int = TITLE_CHARS) -> str:
    """First user message, one line, trimmed to n characters."""
    t = " ".join((text or "").split())
    if not t:
        return "New chat"
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def day_group(ts: float, now: Optional[float] = None) -> str:
    """'Today', 'Yesterday' or 'Earlier' in local time."""
    now = time.time() if now is None else now
    d = time.localtime(ts)
    n = time.localtime(now)
    day = (d.tm_year, d.tm_yday)
    today = (n.tm_year, n.tm_yday)
    if day == today:
        return "Today"
    y = time.localtime(now - 86400)
    if day == (y.tm_year, y.tm_yday):
        return "Yesterday"
    return "Earlier"


class ChatStore:
    """
    ~/.local/share/devos/assistant/chats/
        index.json   {"version": 1, "chats": [{id, title, created, updated}, ...]}
        <id>.json    one History file per conversation

    The old single history.json is migrated into the first chat once.
    A new chat only appears in the index after its first message is saved.
    """

    def __init__(self, data_dir: str = DATA_DIR, turns: int = HISTORY_TURNS):
        self.data_dir = data_dir
        self.dir = os.path.join(data_dir, "chats")
        self.index_path = os.path.join(self.dir, "index.json")
        self.turns = turns
        self.chats: List[Dict[str, object]] = []

    # -- index ------------------------------------------------------------

    def load(self) -> "ChatStore":
        try:
            with open(self.index_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            chats = data.get("chats", []) if isinstance(data, dict) else []
            self.chats = [c for c in chats if isinstance(c, dict) and re.fullmatch(r"[\w-]{1,64}", str(c.get("id", "")))
                          and os.path.isfile(self.path_for(str(c["id"])))]
        except (OSError, ValueError):
            self.chats = []
            self._migrate()
        self.chats.sort(key=lambda c: -float(c.get("updated") or 0))
        return self

    def _migrate(self) -> None:
        old = os.path.join(self.data_dir, "history.json")
        if not os.path.isfile(old):
            return
        h = History(old, self.turns).load()
        if h.messages:
            cid = self.new_id()
            h.path = self.path_for(cid)
            h.save()
            first = next((m["text"] for m in h.messages if m["role"] == "user"), "")
            ts = [float(m.get("ts") or 0) for m in h.messages if m.get("ts")]
            self.chats.append({"id": cid, "title": chat_title(first), "created": min(ts) if ts else time.time(),
                               "updated": max(ts) if ts else time.time()})
        self.save_index()
        try:
            os.replace(old, old + ".migrated")
        except OSError:
            pass

    def save_index(self) -> None:
        try:
            os.makedirs(self.dir, exist_ok=True)
            tmp = self.index_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "chats": self.chats}, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, self.index_path)
        except OSError:
            pass

    # -- chats ------------------------------------------------------------

    @staticmethod
    def new_id() -> str:
        return time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(3).hex()

    def path_for(self, cid: str) -> str:
        return os.path.join(self.dir, f"{cid}.json")

    def get(self, cid: str) -> Optional[Dict[str, object]]:
        return next((c for c in self.chats if c["id"] == cid), None)

    def new_history(self) -> History:
        h = History(self.path_for(self.new_id()), self.turns)
        h.chat_id = os.path.splitext(os.path.basename(h.path))[0]
        return h

    def open(self, cid: str) -> History:
        h = History(self.path_for(cid), self.turns).load()
        h.chat_id = cid
        return h

    def touch(self, history: History) -> Dict[str, object]:
        """Record that `history` was saved: add it to the index or bump it."""
        cid = getattr(history, "chat_id", None) or os.path.splitext(os.path.basename(history.path))[0]
        c = self.get(cid)
        now = time.time()
        if c is None:
            first = next((m["text"] for m in history.messages if m["role"] == "user" and m.get("text")), "")
            if not first:
                first = next((", ".join(m.get("files") or []) for m in history.messages if m["role"] == "user"), "")
            c = {"id": cid, "title": chat_title(first), "created": now, "updated": now}
            self.chats.insert(0, c)
        else:
            c["updated"] = now
            self.chats.sort(key=lambda x: -float(x.get("updated") or 0))
        self.save_index()
        return c

    def rename(self, cid: str, title: str) -> bool:
        c = self.get(cid)
        title = " ".join((title or "").split())
        if c is None or not title:
            return False
        c["title"] = title[:80]
        self.save_index()
        return True

    def delete(self, cid: str) -> bool:
        c = self.get(cid)
        if c is None:
            return False
        self.chats.remove(c)
        try:
            os.remove(self.path_for(cid))
        except OSError:
            pass
        self.save_index()
        return True

    def search(self, query: str = "") -> List[Dict[str, object]]:
        q = (query or "").strip().lower()
        if not q:
            return list(self.chats)
        out = []
        for c in self.chats:
            if q in str(c.get("title", "")).lower():
                out.append(c)
                continue
            try:
                msgs = History(self.path_for(str(c["id"])), self.turns).load().messages
            except Exception:
                msgs = []
            if any(q in str(m.get("text", "")).lower() for m in msgs):
                out.append(c)
        return out

    def grouped(self, query: str = "", now: Optional[float] = None) -> List[Tuple[str, List[Dict[str, object]]]]:
        groups: Dict[str, List[Dict[str, object]]] = {}
        for c in self.search(query):
            groups.setdefault(day_group(float(c.get("updated") or 0), now), []).append(c)
        return [(g, groups[g]) for g in ("Today", "Yesterday", "Earlier") if g in groups]


# ---------------------------------------------------------------------------
# The assistant
# ---------------------------------------------------------------------------

_OCR_WORDS = re.compile(
    r"\b(?:read|text|ocr|extract|copy|transcribe|what does (?:it|this) say|written|words?|"
    r"letters?|type out|scrape|scraping|scraper|question|questions|problem|problems|math|"
    r"formula|equation|solve|solving|answer|quiz|exam|test|mcq|paper|sheet|document|scan|"
    r"screenshot|code|error|log)\b|লেখা|পড়|প্রশ্ন|সমাধান|তুলে|উত্তর|স্ক্র্যাপ|সবগুলো",
    re.I
)

_RE_THANKS = re.compile(
    r"^(?:(?:many\s+)?thanks(?:\s+a\s+lot|\s+so\s+much|\s+brother|\s+bro|\s+boss|\s+dear)?|"
    r"thank\s+you(?:\s+so\s+much|\s+very\s+much|\s+brother|\s+bro|\s+boss)?|"
    r"thx|thnx|tnx|dhonnobad|dhonnobaad|ধন্যবাদ|shukriya|jazakallah|onek\s+dhonnobad)[\s!.,:;]*$", re.I)

_RE_ACK = re.compile(
    r"^(?:ok|okay|alright|got\s+it|fine|cool|great|awesome|perfect|thik\s+ache|ঠিক\s+আছে|accha|আচ্ছা|done)[\s!.,:;]*$", re.I)

_RE_GREETING = re.compile(
    r"^(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|হ্যালো|সালাম|"
    r"আসসালামু\s+আলাইকুম)[\s!?,.]*$", re.I)

_RE_STATUS = re.compile(
    r"^(?:how\s+are\s+you(?:\s+doing)?(?:\s+today)?|"
    r"kemon\s+(?:acho|aco|achho|achhen|achen|asen|aso|ase)|"
    r"(?:ami\s+)?kemon\s+(?:acho|aco|achho)|"
    r"কেমন\s+(?:আছো|আছ|আছেন|আছো\??)|"
    r"valoni|bhalo\s+(?:acho|aco)|how's\s+it\s+going|how\s+r\s+u|"
    r"are\s+you\s+(?:ok|okay|all\s+right)(?:\s+today)?)"
    r"[\s!?,.:;]*$",
    re.I,
)


def talk_topic(text: str, history: Optional[History]) -> str:
    """One line of what this chat is already about, so a new sentence stays on it."""
    bits: List[str] = []
    current = " ".join((text or "").split())
    if history is not None:
        for m in history.messages:
            if m.get("role") != "user":
                continue
            line = " ".join(str(m.get("text") or "").split())
            if not line or line == current:
                continue
            if len(line) > 120:
                line = line[:119].rstrip() + "…"
            bits.append(line)
    bits = bits[-2:]
    if not bits:
        return ""
    return "\n\nStay on what they have been talking about: " + " · ".join(bits)


def fast_chat_reply(text: str, history: Optional[History] = None) -> Optional[Reply]:
    """Instant (< 1ms) contextual response for common pleasantries, thanks, and acknowledgments,
    eliminating 20s cold-start model reload and heavy CPU prompt evaluation."""
    t = (text or "").strip()
    if not t or len(t) > 60:
        return None

    is_bn = bool(re.search(r"[\u0980-\u09FF]|kemon|dhonno|thik|accha|bhalo|shukriya|shob", t, re.I))

    if _RE_GREETING.fullmatch(t):
        answer = "হ্যালো। আজ কী নিয়ে কথা বলতে চান?" if is_bn else "Hello! What would you like to talk about today?"
        return Reply(answer, source="model")

    if _RE_THANKS.match(t):
        if is_bn:
            ans = "স্বাগতম। আর কী নিয়ে গল্প করতে চান?"
        else:
            ans = "You're very welcome. What else is on your mind?"
        return Reply(ans, source="model")

    if _RE_ACK.match(t):
        if is_bn:
            ans = "ঠিক আছে। এরপর কী নিয়ে কথা বলবেন?"
        else:
            ans = "Got it. What do you want to talk about next?"
        return Reply(ans, source="model")

    if _RE_STATUS.match(t):
        if is_bn:
            ans = "আলহামদুলিল্লাহ, আমি ভালো আছি। আপনি কেমন আছেন? আজ কী নিয়ে কথা বলবেন?"
        else:
            ans = "I'm good, and ready to talk. How has your day been?"
        return Reply(ans, source="model")

    return None


class Assistant:
    def __init__(self, model: Optional[LocalModel] = None, ctx: Optional[tools.ToolContext] = None,
                 which: Callable = None):
        self.model = model or LocalModel()
        self.ctx = ctx or tools.ToolContext()
        self.which = which or self.ctx.which
        self._pc_facts: Optional[str] = None
        self._doc_cache: Dict[str, str] = {}

    # -- routing ----------------------------------------------------------

    def plan(self, text: str, history: Optional[History] = None) -> tools.RouteResult:
        """Route a request. The chat's earlier user messages let "install this"
        refer to a link or app named before."""
        context: List[str] = []
        if history is not None:
            context = [str(m.get("text") or "") for m in history.messages if m.get("role") == "user"]
            if context and context[-1].strip() == (text or "").strip():
                context = context[:-1]      # the message being answered
        return tools.route(text, self.ctx, context=context[-4:])

    def run_actions(self, actions: List[tools.Action], original: str, leftover: str = "",
                    history: Optional[History] = None, dry_run: bool = False,
                    on_delta: Optional[Callable[[str], None]] = None,
                    cancel: Optional[StreamHandle] = None) -> List[Reply]:
        replies: List[Reply] = []
        fallback = False
        for i, a in enumerate(actions):
            if i > 0 and not dry_run:
                # Smooth sequential execution so apps/browser/windows don't collide
                time.sleep(1.0)
            if a.name == "social_post" and not a.args.get("text") and a.args.get("topic") and not dry_run:
                try:
                    plat_info = getattr(tools, "SOCIAL_PLATFORMS", {}).get(
                        str(a.args.get("platform", "")).lower(), ("Social Media", "")
                    )
                    draft = self.generate_post(str(a.args["topic"]), plat_info[0])
                    if draft:
                        a.args["text"] = draft
                except Exception:
                    pass
            if a.name == "read_url" and not dry_run:
                replies.append(self.handle_read_url(a, original, on_delta=on_delta, cancel=cancel))
                continue
            res = tools.execute(a, self.ctx, dry_run=dry_run)
            if res.data and res.data.get("url"):
                setattr(self.ctx, "last_website", res.data["url"])
            if a.name == "open_app" and not a.args.get("strong") and res.data.get("not_found"):
                fallback = True
                continue
            replies.append(Reply(res.text, ok=res.ok, buttons=list(res.buttons), source="tool", data=dict(res.data or {})))
        if fallback and not replies:
            return [self.chat(original, history, on_delta=on_delta, cancel=cancel)]
        if leftover:
            replies.append(self.chat(leftover, history, on_delta=on_delta, cancel=cancel))
        return replies

    def generate_post(self, topic: str, platform: str = "Social Media") -> str:
        prompt = (
            f"Write a short, engaging {platform} post about: {topic}.\n"
            "Requirements:\n"
            "- Output ONLY the final post text ready to publish.\n"
            "- Keep it natural and concise (1-3 sentences) with 1-2 relevant hashtags.\n"
            "- Do not include any instructions, meta text, greetings, or quotation marks."
        )
        try:
            raw = self.model.chat([
                {"role": "system", "content": "You are a professional social media writer. You output only the ready-to-publish post text itself."},
                {"role": "user", "content": prompt}
            ], max_tokens=200, temperature=0.6)
            cleaned = scrub(raw).strip()
            if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in "\"'":
                cleaned = cleaned[1:-1].strip()
            return cleaned
        except Exception:
            return ""

    # -- free-form chat ---------------------------------------------------

    def pc_facts(self) -> str:
        if self._pc_facts is None:
            try:
                info = tools.gather_system_info(self.ctx)
                cpu = info["cpu"]
                ram = info["ram"]
                gpu = ", ".join(info.get("gpu") or []) or "integrated graphics"
                vol = (info.get("volumes") or [{}])[0]
                self._pc_facts = (f"PC facts: processor {cpu['model']} with {cpu['cores']} cores; "
                                  f"{tools.human_size(ram['total'])} RAM; graphics {gpu}; "
                                  f"{tools.human_size(vol.get('free'))} free on the system disk; "
                                  f"system {info['os']['name']}.")
            except Exception:
                self._pc_facts = ""
        return self._pc_facts

    def _recent_file_context(self, history: Optional[History]) -> Optional[Dict[str, str]]:
        """Find the most recent file attachment from chat history and extract/cache its text."""
        if not history or not getattr(history, "messages", None):
            return None
        for m in reversed(history.messages):
            paths = [p for p in (m.get("paths") or []) if os.path.isfile(p)]
            if paths:
                p = paths[0]
                name = os.path.basename(p)
                if p in self._doc_cache:
                    text = self._doc_cache[p]
                else:
                    kind = documents.kind_of(p)
                    text = ""
                    if kind == "image":
                        text, _ = vision.ocr(p, self.which)
                    elif kind in ("pdf", "text", "docx"):
                        text, _ = documents.extract_text(p, self.which)
                    if text:
                        self._doc_cache[p] = text
                if text and len(text.strip()) >= 15:
                    return {"name": name, "path": p, "text": text}
        return None

    def _question_needs_file(self, text: str, history: Optional[History]) -> bool:
        """Only pull an old attachment when this question is about it.

        Reading a photo or PDF on every later question held Thinking… and made
        the prompt too long for a fast first word.
        """
        if _DOC_HINT.search(text or ""):
            return True
        if history is None or not getattr(history, "messages", None):
            return False
        users = [m for m in history.messages if m.get("role") == "user"]
        if users and str(users[-1].get("text") or "").strip() == (text or "").strip():
            users = users[:-1]
        if not users:
            return False
        return bool(users[-1].get("paths"))

    def chat(self, text: str, history: Optional[History] = None,
             on_delta: Optional[Callable[[str], None]] = None, cancel: Optional[StreamHandle] = None,
             reply_lang: Optional[str] = None, talk: bool = False) -> Reply:
        """on_delta(piece) gets the answer as it is written (streaming); cancel.stop() ends it early.

        reply_lang: ``en`` / ``bn`` — answer in that language (voice turns match what the user spoke).
        talk: a voice conversation. Short prompt, short reply, stay on their topic.
        """
        fast = fast_chat_reply(text, history)
        if fast is not None:
            if on_delta is not None:
                on_delta(fast.text)
            return fast

        # Prefer explicit voice/settings lang; otherwise detect from this message
        # (Bangla script, Romanized Bangla, or other scripts).
        lang = reply_lang
        if lang not in ("bn", "en", "auto"):
            try:
                from voice import detect_user_language
                lang = detect_user_language(text)
            except Exception:
                lang = "en"

        if talk:
            system = TALK_PROMPT
            if lang == "bn":
                instruction = "Reply only in বাংলা, as spoken sentences."
            elif lang == "en":
                instruction = "Reply only in spoken English."
            else:
                instruction = "Reply in the same language they used, as spoken sentences."
            # Keep the cached prefix identical to voice warm-up. Per-turn
            # language and topic context belong after the conversation history.
            asked = text + "\n\n" + instruction + talk_topic(text, history)
            budget = voice_reply_max_tokens(text)
            temp = TALK_TEMPERATURE
            past = history.for_model(limit=6, chars=800, assistant_chars=500,
                                     current_text=text) if history is not None else []
        else:
            # Language stays on the user turn. Putting it in the system prompt made
            # every question re-read the whole prompt before the first word.
            asked = text
            if lang == "bn":
                asked = text + "\n\n(Reply in বাংলা.)"
            elif lang == "auto":
                asked = text + "\n\n(Reply in the user's language.)"
            # A line under the question keeps a small model on the question itself.
            # It is not part of the cached system prompt, so the first word stays fast.
            if _OPEN_REPLY.search(text or "") or len(text or "") > 140:
                asked += "\n\n(Answer this directly.)"
            system = chat_system_prompt()
            if self._question_needs_file(text, history):
                doc_ctx = self._recent_file_context(history)
                if doc_ctx:
                    excerpt = doc_ctx["text"][:1200]
                    asked = f"[From {doc_ctx['name']}]\n{excerpt}\n\n{asked}"
            budget = reply_max_tokens(text)
            temp = 0.2
            past = history.for_model(limit=4, chars=400, assistant_chars=220,
                                     current_text=text) if history is not None else []

        messages = [{"role": "system", "content": system}]
        if past:
            messages += past
        messages.append({"role": "user", "content": asked})

        try:
            if on_delta is not None:
                answer = self.model.chat(
                    messages, on_delta=on_delta, cancel=cancel,
                    max_tokens=budget, temperature=temp,
                )
            else:
                answer = self.model.chat(messages, max_tokens=budget, temperature=temp)
        except ModelUnavailable as exc:
            if str(exc) == MODEL_OFFLINE:
                start_ai_service()
            return Reply(str(exc), ok=False, source="system")
        stopped = cancel is not None and cancel.stopped
        if not answer:
            if stopped:
                return Reply("Stopped.", ok=False, source="system")
            return Reply("I don't have an answer for that. Try asking it another way.", ok=False, source="model")
        return Reply(scrub(answer), source="model")

    def _ask(self, prompt: str) -> str:
        return self.model.chat([
            {"role": "system", "content": "You read documents for the user. Be accurate and brief. Use Markdown bullets."},
            {"role": "user", "content": prompt},
        ])

    def _ask_spoken(self, prompt: str) -> str:
        return self.model.chat([
            {"role": "system", "content": (
                "You read web pages aloud for the user. Write clear spoken prose "
                "(short paragraphs, no bullet lists, no URLs). Match the user's language. "
                "Stay faithful to the page; do not invent facts."
            )},
            {"role": "user", "content": prompt},
        ])

    def handle_read_url(self, action: tools.Action, original: str = "",
                        on_delta: Optional[Callable[[str], None]] = None,
                        cancel: Optional[StreamHandle] = None) -> Reply:
        """Fetch a page, then summarize or rewrite it for TTS (pore sunao)."""
        res = tools.execute(action, self.ctx, dry_run=False)
        if not res.ok:
            return Reply(res.text, ok=False, source="tool", data=dict(res.data or {}))
        data = dict(res.data or {})
        url = str(data.get("url") or action.args.get("url") or "")
        title = str(data.get("title") or "")
        page = str(data.get("text") or "")
        speak = bool(data.get("speak") or action.args.get("speak"))
        question = str(data.get("question") or original or "")
        words = int(data.get("words") or len(page.split()))
        if url:
            setattr(self.ctx, "last_website", url)
        if page:
            self._doc_cache[url or title or "page"] = page
        name = f"“{title}”" if title else "this page"
        open_btn = [("Open page", tools.Action("open_url", {"url": url, "browser": "default"},
                                               label="Open page"))] if url else []
        try:
            if speak:
                # Spoken rewrite: keep length friendly for TTS (~2–4 min max).
                plan = documents.summary_plan(page, budget=5000, max_calls=3)
                if len(plan) == 1:
                    prompt = (
                        f"Read {name} out loud for the user. Write a clear spoken summary "
                        f"in 8–14 short sentences (or fewer if the page is short). "
                        f"Match the language of this request: {question[:200] or 'English'}.\n\n"
                        f"---\n{plan[0]}\n---"
                    )
                    body = self._ask_spoken(prompt).strip()
                else:
                    partials = []
                    for i, section in enumerate(plan, 1):
                        partials.append(self._ask_spoken(
                            f"Part {i}/{len(plan)} of {name}. List the key facts in 3–5 short spoken sentences.\n\n---\n{section}\n---"
                        ).strip())
                    joined = "\n\n".join(partials)
                    body = self._ask_spoken(
                        f"Combine these notes into one spoken reading of {name}: "
                        f"smooth paragraphs, no bullets, no repetition. "
                        f"Match the language of: {question[:200] or 'English'}.\n\n{joined[:5000]}"
                    ).strip()
                if on_delta is not None and body:
                    on_delta(body)
                header = f"**{title or 'Web page'}** — reading aloud\n\n" if title else ""
                return Reply(header + scrub(body, os_names=False), source="tool",
                             buttons=open_btn, data={"url": url, "speak": True, "words": words})
            # Default: summarize the page. Only answer a specific question when
            # the user clearly asks who/what/when/… beyond “read/summarize this”.
            specific = bool(re.search(
                r"\b(?:what|who|when|where|why|how many|how much|which|does|did|is there|"
                r"কী|কি|কে|কখন|কোথায়|কেন|কত)\b",
                question or "", re.I,
            )) and not documents.wants_summary(question)
            if specific:
                answer = documents.answer_question(page, question, self._ask, name=name)
                if on_delta is not None and answer:
                    on_delta(answer)
                body = f"**From {title or url}:**\n\n{scrub(answer, os_names=False)}"
            else:
                summary, _calls = documents.summarize(page, self._ask, name=name)
                if on_delta is not None and summary:
                    on_delta(summary)
                body = f"**Summary of {title or url}** ({words:,} words)\n\n{scrub(summary, os_names=False)}"
            return Reply(body, source="tool", buttons=open_btn,
                         data={"url": url, "speak": False, "words": words})
        except ModelUnavailable as exc:
            if str(exc) == MODEL_OFFLINE:
                start_ai_service()
            preview = page[:1200].strip()
            return Reply(
                f"{exc}\n\nHere is the start of the page:\n\n```\n{preview}\n```",
                ok=False, source="tool", buttons=open_btn, data={"url": url},
            )

    # -- attachments ------------------------------------------------------

    def handle_attachments(self, text: str, paths: List[str], history: Optional[History] = None) -> List[Reply]:
        replies = []
        for p in paths:
            kind = documents.kind_of(p)
            name = os.path.basename(p)
            if kind == "image":
                replies.append(self.handle_image(p, text))
            elif kind in ("pdf", "text", "docx"):
                replies.append(self.handle_document(p, text))
            else:
                replies.append(Reply(f"I can't read **{name}**. I can read PDF, Word (.docx), text and Markdown "
                                     "files, and PNG/JPG/WebP images.", ok=False, source="doc"))
        return replies

    def handle_document(self, path: str, question: str) -> Reply:
        name = os.path.basename(path)
        text, problem = documents.extract_text(path, which=self.which)
        if problem:
            return Reply(f"**{name}:** {problem}", ok=False, source="doc")
        if text:
            self._doc_cache[path] = text
        words = len(text.split())
        try:
            if documents.wants_summary(question):
                summary, calls = documents.summarize(text, self._ask, name=f"“{name}”")
                body = f"**Summary of {name}** ({words:,} words)\n\n{scrub(summary, os_names=False)}"
            else:
                answer = documents.answer_question(text, question, self._ask, name=f"“{name}”")
                body = f"**From {name}:**\n\n{scrub(answer, os_names=False)}"
            return Reply(body, source="doc")
        except ModelUnavailable as exc:
            preview = text[:1500].strip()
            return Reply(f"{exc}\n\nHere is the start of **{name}** ({words:,} words):\n\n```\n{preview}\n```",
                         ok=False, source="doc")

    def handle_image(self, path: str, question: str) -> Reply:
        name = os.path.basename(path)
        q = (question or "").strip()
        wants_text = bool(_OCR_WORDS.search(q.lower())) if q else False
        vision_ready = vision.model_installed() and vision.runtime_supported()[0]

        # 1. Check OCR first: tesseract is fast (~1s) and accurate on text/documents/question papers
        ocr_text, problem = ("", vision.OCR_MISSING)
        if vision.ocr_available(self.which):
            ocr_text, problem = vision.ocr(path, self.which)

        has_text = bool(ocr_text and len(ocr_text.strip()) >= 15)
        if has_text:
            self._doc_cache[path] = ocr_text

        # 2. If it is purely a photograph without text and the user didn't ask for text:
        if vision_ready and not has_text and not wants_text:
            try:
                answer = vision.VisionModel.describe(path, q)
                return Reply(f"**{name}:** {scrub(answer, os_names=False)}", source="image")
            except Exception as exc:
                sys.stderr.write(f"assistant: vision failed: {exc}\n")

        buttons = []
        if not vision_ready:
            buttons.append((vision.download_button_label(), "download_vision"))

        # 3. If the image has readable text:
        if has_text:
            is_scrape = bool(re.search(r"\b(?:scrape all|extract all|all questions|show all questions|all text|raw text|full text|whole text|read all|everything|সবগুলো প্রশ্ন)\b", q, re.I)) if q else False
            if is_scrape:
                # Return the accurately extracted questions and text directly without hallucination
                body = f"**Text in {name}:**\n\n```text\n{ocr_text.strip()}\n```"
                return Reply(body, source="image")

            if (wants_text and not q) or (not q):
                body = f"**Text in {name}:**\n\n```text\n{ocr_text.strip()}\n```"
                return Reply(body, source="image")

            # A specific question or instruction about the text: answer with the local LLM
            try:
                prompt = (
                    f"This text was extracted from an image ({name}):\n---\n{ocr_text[:3000]}\n---\n"
                    f"Using it, answer: {q}"
                )
                answer = self.model.chat([
                    {"role": "system", "content": "You are DevOS AI. Answer accurately, directly and clearly using the text from the image."},
                    {"role": "user", "content": prompt}
                ], max_tokens=1024)
                return Reply(f"**{name}:** {scrub(answer, os_names=False)}", source="image")
            except Exception:
                return Reply(f"**Text in {name}:**\n\n```text\n{ocr_text.strip()}\n```", source="image")

        # 4. If no text was found and vision model is available:
        if vision_ready:
            try:
                answer = vision.VisionModel.describe(path, q)
                return Reply(f"**{name}:** {scrub(answer, os_names=False)}", source="image")
            except Exception as exc:
                sys.stderr.write(f"assistant: vision failed: {exc}\n")

        # 5. Fallback messages when neither text nor vision answered:
        lines = []
        if problem and problem != vision.OCR_MISSING:
            lines.append(problem)
        if not vision_ready:
            ok, why = vision.runtime_supported()
            if ok:
                lines.append(f"Photo understanding needs a one-time **{vision.download_size_label()}** download. "
                             "After that, everything runs on this PC.")
            else:
                lines.append(f"Photo understanding isn't available: {why}")
                buttons = []
        if problem == vision.OCR_MISSING:
            lines.append("Reading the text in images isn't available on this PC yet.")
        elif not ocr_text and vision.ocr_available(self.which):
            lines.append("I didn't find any text in this image.")
        return Reply(f"**{name}:** " + " ".join(lines), ok=False, source="image", buttons=buttons)
