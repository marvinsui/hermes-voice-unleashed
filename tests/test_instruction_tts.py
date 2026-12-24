"""Per-sentence VoxCPM2 instructions use isolated TTS requests."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from voice_unleashed.session import VoiceSession


class Page:
    def __init__(self):
        self.frames = []

    async def send(self, message):
        self.frames.append(json.loads(message))


class Request:
    def __init__(self, request_id):
        self.request_id = request_id
        self.sent = []
        self.done_sent = False
        self.cancelled = False

    async def send(self, text):
        self.sent.append(text)

    async def done(self):
        self.done_sent = True

    async def cancel(self):
        self.cancelled = True


class Duplex:
    def __init__(self):
        self.requests = []

    def tts_request(self, **kwargs):
        request = Request(f"r{len(self.requests) + 1}")
        self.requests.append(request)
        return request


@pytest.fixture
async def session():
    page, duplex = Page(), Duplex()
    client = SimpleNamespace(tts_engine="voxcpm2")
    voice = VoiceSession(page, client)
    voice.duplex = duplex
    voice.turn_engine = "tyger"
    voice.tracker = SimpleNamespace(reply_text=lambda: None, reply_ended=lambda: None)
    voice._open_reply()
    yield voice, page, duplex


async def test_each_complete_instruction_sentence_is_a_done_request_and_page_keeps_original(session):
    voice, page, duplex = session
    await voice._show("(Warm, gentle.)Hello. ", "(Warm, gentle.)Hello. ")
    await voice._show("(Bright and encouraging.)Now begin.", "(Bright and encouraging.)Now begin.")

    assert [r.sent for r in duplex.requests] == [["(Warm, gentle.)Hello."],
                                                  ["(Bright and encouraging.)Now begin."]]
    assert all(r.done_sent for r in duplex.requests)
    assert "".join(f["text"] for f in page.frames if f["type"] == "reply_delta") == \
        "(Warm, gentle.)Hello. (Bright and encouraging.)Now begin."


async def test_unpunctuated_final_instruction_sentence_flushes_at_reply_end(session):
    voice, _, duplex = session
    await voice._show("(Calm.)A final thought", "(Calm.)A final thought")
    assert duplex.requests == []
    await voice._end_reply(voice.reply_id)
    assert len(duplex.requests) == 1
    assert duplex.requests[0].sent == ["(Calm.)A final thought"]
    assert duplex.requests[0].done_sent


async def test_old_audio_end_cannot_finish_new_reply_and_requests_finish_in_any_order(session):
    voice, _, duplex = session
    await voice._show("(Warm.)First. (Bright.)Second.", "(Warm.)First. (Bright.)Second.")
    old = [r.request_id for r in duplex.requests]
    assert len(old) == 2
    await voice._end_reply(voice.reply_id)
    await voice._on_audio_end({"request_id": old[1], "reason": "complete"})
    assert voice.reply_request is None or voice.reply_request.request_id != old[1]
    voice._open_reply()
    await voice._show("(Calm.)New reply.", "(Calm.)New reply.")
    new = duplex.requests[-1]
    await voice._on_audio_end({"request_id": old[0], "reason": "complete"})
    assert voice.reply_open and voice.reply_request is new
    assert not new.cancelled
    await voice._end_reply(voice.reply_id)
    await voice._on_audio_end({"request_id": new.request_id, "reason": "complete"})
    assert not voice.reply_open


async def test_cancel_drops_and_cancels_every_request(session):
    voice, _, duplex = session
    await voice._show("(Warm.)First. (Bright.)Second.", "(Warm.)First. (Bright.)Second.")
    requests = list(duplex.requests)
    await voice._close_reply("barge")
    assert all(r.request_id in voice._dropped and r.cancelled for r in requests)
    assert voice.reply_request is None


async def test_barge_on_any_current_voxcpm2_request_cancels_every_request(session):
    voice, _, duplex = session
    voice.tracker.reply_ended = lambda: None
    await voice._show("(Warm.)First. (Bright.)Second.", "(Warm.)First. (Bright.)Second.")
    requests = list(duplex.requests)
    assert len(requests) == 2

    await voice._on_barge({"request_id": requests[0].request_id})

    assert not voice.reply_open
    assert all(r.request_id in voice._dropped for r in requests)
    assert not requests[0].cancelled  # VoiceManager already stopped the barged request
    assert requests[1].cancelled  # the other sentence stream was explicitly stopped


async def test_barge_on_old_generation_voxcpm2_request_leaves_new_reply_alone(session):
    voice, _, duplex = session
    voice.tracker.reply_ended = lambda: None
    await voice._show("(Warm.)Old reply.", "(Warm.)Old reply.")
    old = duplex.requests[-1]
    voice._open_reply()
    await voice._show("(Bright.)Current reply.", "(Bright.)Current reply.")
    current = duplex.requests[-1]

    await voice._on_barge({"request_id": old.request_id})

    assert voice.reply_open and voice.reply_request is current
    assert not current.cancelled and current.request_id not in voice._dropped


async def test_non_voxcpm2_remains_single_streaming_request():
    page, duplex = Page(), Duplex()
    voice = VoiceSession(page, SimpleNamespace(tts_engine="voxtream"))
    voice.duplex = duplex
    voice.tracker = SimpleNamespace(reply_text=lambda: None, reply_ended=lambda: None)
    voice._open_reply()
    await voice._show("One. Two.", "One. Two.")
    await voice._end_reply(voice.reply_id)
    assert len(duplex.requests) == 1
    assert "".join(duplex.requests[0].sent) == "One. Two."
