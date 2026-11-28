"""Avoid inference for simple greetings and retain the voice prompt cache prefix."""

from pathlib import Path
import sys
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components/assistant"))
import engine
import voice


@pytest.mark.parametrize("text", [
    "Are you ok today?", "Are you okay?", "Hello!", "Good morning", "হ্যালো",
])
def test_small_talk_streams_without_model_inference(text):
    model = Mock()
    delta = Mock()
    assistant = engine.Assistant(model=model)
    reply = assistant.chat(text, on_delta=delta, talk=True)
    assert reply.text
    delta.assert_called_once_with(reply.text)
    model.chat.assert_not_called()


@pytest.mark.parametrize("text", [
    "Hello, can you explain databases?",
    "Are you okay with explaining how my application should work?",
    "How can I speed up my computer?",
])
def test_substantive_questions_do_not_use_greeting_shortcuts(text):
    assert engine.fast_chat_reply(text) is None


def test_voice_prompt_is_stable_and_keeps_topic_and_language(tmp_path):
    model = Mock()
    model.chat.return_value = "Here is an answer."
    assistant = engine.Assistant(model=model)
    history = engine.History(str(tmp_path / "chat.json"))
    history.add("user", "I am developing a client management application")
    assistant.chat("What should I build first?", history, talk=True, reply_lang="en")
    first = model.chat.call_args.args[0]
    history.add("user", "Now I want to discuss the database")
    assistant.chat("ডেটাবেস কীভাবে বানাব?", history, talk=True, reply_lang="bn")
    second = model.chat.call_args.args[0]
    assert first[0]["content"] == second[0]["content"] == engine.TALK_PROMPT
    assert "client management" in first[-1]["content"]
    assert "database" in second[-1]["content"]
    assert "বাংলা" in second[-1]["content"]


def test_chat_and_voice_warmup_use_separate_cached_prefixes():
    model = Mock()
    with patch.object(engine, "_PRELOAD_AT", {}), \
         patch.object(engine, "start_ai_service"), \
         patch.object(engine, "request_ai_awake"), \
         patch.object(engine, "chat_system_prompt", return_value="Stable text prompt"), \
         patch.object(engine, "LocalModel", return_value=model):
        assert engine.preload_chat_model()
        assert engine.preload_voice_model()
        assert engine.preload_chat_model()
        assert engine.preload_voice_model()
    assert model.chat.call_count == 2
    prompts = [call.args[0][0]["content"] for call in model.chat.call_args_list]
    assert prompts == ["Stable text prompt", engine.TALK_PROMPT]


def test_failed_voice_warmup_can_retry():
    model = Mock()
    model.chat.side_effect = [RuntimeError("starting"), "ok"]
    with patch.object(engine, "_PRELOAD_AT", {}), \
         patch.object(engine, "start_ai_service"), \
         patch.object(engine, "request_ai_awake"), \
         patch.object(engine, "LocalModel", return_value=model):
        assert not engine.preload_voice_model()
        assert engine.preload_voice_model()
    assert model.chat.call_count == 2


def test_long_voice_question_has_room_for_a_substantive_answer(tmp_path):
    question = (
        "I build applications and Chrome extensions for clients in other countries. "
        "How can I identify potential clients, contact them, explain the service, "
        "and follow up without sounding generic? Give me a practical step by step plan. "
    ) * 3
    model = Mock()
    model.chat.return_value = "Start by choosing a specific customer group."
    assistant = engine.Assistant(model=model)
    history = engine.History(str(tmp_path / "chat.json"))
    earlier = "I am building a client management application. " * 10
    history.add("user", earlier)
    history.add("assistant", "We can plan the outreach and client workflow.")
    history.add("user", question)
    assistant.chat(question, history, talk=True, reply_lang="en")
    messages = model.chat.call_args.args[0]
    assert model.chat.call_args.kwargs["max_tokens"] == 768
    assert model.chat.call_args.kwargs["temperature"] <= 0.4
    assert messages[-1]["content"].startswith(question)
    assert sum(message["content"].startswith(question[:100]) for message in messages) == 1
    assert messages[1]["content"] == earlier
    assert "2 to 4 short" not in messages[0]["content"]
    assert "pass the time" not in messages[0]["content"]
    assert "concrete steps" in messages[0]["content"]


def test_spoken_reply_depth_matches_request():
    assert engine.voice_reply_max_tokens("Tell me a joke.") == engine.TALK_MAX_TOKENS
    assert engine.voice_reply_max_tokens("How can I reach clients in other countries?") == 512
    assert engine.voice_reply_max_tokens("Explain my marketing plan in detail") == 768
    assert engine.voice_reply_max_tokens("Give a short answer about my marketing plan") == engine.TALK_MAX_TOKENS


def test_long_spoken_turn_is_not_cut_at_28_seconds():
    recorder = voice.Recorder(call_mode=True)
    assert recorder.vad.max_s == 120
    loud = [1600] * (voice.RATE * voice.FRAME_MS // 1000)
    for _ in range(int(35 * 1000 / voice.FRAME_MS)):
        assert not recorder.vad.feed(loud)
    assert recorder.vad.heard_speech
    assert recorder.vad.stop_reason != "max"


def test_long_transcript_respects_explicit_language():
    from types import SimpleNamespace
    model = Mock()
    model.transcribe.return_value = [SimpleNamespace(text="How can I reach clients?")]
    pcm = b"\0" * int((voice.LONG_UTTERANCE_S + 1) * voice.RATE * 2)
    with patch.object(voice, "_preferred_stt_language", return_value="en"), \
         patch.object(voice, "pcm_to_float", return_value="audio"), \
         patch.object(voice.Transcriber, "load", return_value=model), \
         patch.object(voice.Transcriber, "_pick_bn_en") as compare:
        transcript = voice.Transcriber.transcribe(pcm)
    assert "reach clients" in transcript
    model.transcribe.assert_called_once_with("audio", language="en")
    compare.assert_not_called()
