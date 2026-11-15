"""Whisper sometimes writes a whole clip in lowercase without full stops; FLOW must notice (and retry with its prompt),
and dialogue dashes it adds ("- Who are you") must not reach the captions."""
import os, sys, tempfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E

raw = [" that's just going who are you guys yo who you guys dressed as hey do you know who this is george",
       " george washington yes sir do you know who this is bro god bless mike malak good to meet you hey"]
good = [" That's the way that's going. Who are you guys dressed as? Do you know who this is?",
        " This is George. George Washington. Yes, sir. Do you know who this is, bro? God bless."]
assert not E.punctuated(raw), "the George transcript reads as unpunctuated"
assert E.punctuated(good)
assert E.punctuated(["hi there"]), "too short to judge: leave it"
assert E.clean_word("- Who") == "Who" and E.clean_word("—Yes,") == "Yes," and E.clean_word("-") == ""
assert E.clean_word("well-known") == "well-known"
assert E.WHISPER_PROMPTS[0] and "?" not in E.WHISPER_PROMPTS[0], "a question in the first prompt made whisper write dialogue dashes"
js = {"transcription": [{"text": " - Who are you?", "offsets": {"from": 0, "to": 900},
                         "tokens": [{"text": " -", "offsets": {"from": 0, "to": 100}}, {"text": " Who", "offsets": {"from": 100, "to": 300}},
                                    {"text": " are", "offsets": {"from": 300, "to": 500}}, {"text": " you?", "offsets": {"from": 500, "to": 900}}]}]}
import types; sys.modules["flow_signals"] = types.SimpleNamespace(unshift_vad=lambda js: None)
words, _ = E.wcpp_words(js)
assert [w[0] for w in words] == ["Who", "are", "you?"], words
print("transcript style ok")
