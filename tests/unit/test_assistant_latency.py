"""Avoid inference for simple greetings and retain the voice prompt cache prefix."""

from pathlib import Path
import sys
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components/assistant"))
import engine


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
