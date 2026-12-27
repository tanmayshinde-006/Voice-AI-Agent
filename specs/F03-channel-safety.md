# F03. Customer channel and safety screen
**Goal:** simulate the phone, and catch dangerous or opt-out phrases without an LLM.
**Covers:** text or voice simulation, Hindi/English, test cases 6 and 8. **Depends on:** F01. **Time:** 30 min.

## T3.1 Channel interface and scripted channel
- `channels/base.py`: the `CustomerChannel` protocol from 00-contracts.
- `channels/scripted.py`: built from one scenario file (`data/scenarios/*.json`). `dial` reads `scripts[visit_id].attempts[attempt-1].answered`. `listen` returns the next item of `keys`, then of `replies`, for that visit; returns None when exhausted. `say` records and prints the line. A missing visit script means "did not answer".
**Accept:** unit test loads case1.json and receives "7" three times, then None.

## T3.2 Console channel
- `channels/console.py`: `dial` asks "Answer call? (y/n)", `say` prints `AGENT:`, `listen` uses `input("CUSTOMER: ")`; empty line = None.
**Accept:** used by `chat --visit V001` after F08.

## T3.3 Safety screen (`services/safety.py`)
- `screen(text)`: lower-case, then regex lists. Return "urgent" before "do_not_call".
- Urgent: burning, burnt smell, smoke, fire, spark, electric shock, gas leak, jalne, jalne ki smell/badbu, dhuan, aag, current lag, जलने, धुआं, आग, करंट, चिंगारी.
- Do not call: do not call, don't call, stop calling, call mat karo, phone mat karna, दोबारा कॉल मत, फ़ोन मत.
- Use word boundaries for short Latin words (so "aag" does not match inside another word).
- A false positive is acceptable: it only sends the case to a human.
**Accept:** parametrised test with at least 3 positive and 3 negative phrases per list, including Hindi.

## T3.4 Speech input (optional, do last, skip if short of time)
- `channels/speech.py`: `transcribe(path) -> str` using the Groq SDK, model `whisper-large-v3-turbo`.
- A scripted reply written as `{"audio": "data/audio/reply1.m4a"}` is transcribed before being returned.
**Accept:** one Hindi recording of your own voice returns text.

## Understand before moving on
- *Why rules and an LLM for urgency?* Rules are instant and predictable; `TurnAnalysis.urgent` catches wording the rules miss. Either one triggers escalation.
- *How would real telephony fit?* A Twilio or Exotel class implementing the same three methods; agents do not change.
