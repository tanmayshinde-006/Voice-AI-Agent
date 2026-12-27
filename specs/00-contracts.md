# 00. Shared contracts (read before every feature)

## Folder layout
```
app/
  config.py  cli.py  models.py  llm.py
  db/        schema.sql  postgres.py  mongo.py  seed.py
  services/  safety.py  booking.py  records.py  rag.py  triage.py
  channels/  base.py  scripted.py  console.py  speech.py
  agents/    calling.py  detail.py  decision.py  handoff.py
  graph/     state.py  build.py
data/        seed.json  faq.md  price_list.md  scenarios/  finetune_samples.jsonl
tests/       docs/       specs/
requirements.txt  docker-compose.yml  .env.example  README.md
```

## Fixed values
| Name | Values |
|---|---|
| SlotCode | S1 09:00-11:00, S2 11:00-13:00, S3 14:00-16:00, S4 16:00-18:00 |
| CallOutcome | confirm, cancel, reschedule, no_answer, invalid_input, do_not_call, urgent |
| VisitStatus | scheduled, waitlisted, confirmed, cancelled, reschedule_pending, unconfirmed, needs_human |
| BookingStatus | held (booked, not yet confirmed), confirmed, released |
| TaskReason | urgent_safety, do_not_call, wrong_key, no_answer, unclear_slot, unanswered_question, not_home_reschedule, slot_unavailable, llm_failure |
| Priority | 1 urgent, 2 high, 3 normal |

Limits: MAX_CALL_ATTEMPTS=2, MAX_KEY_TRIES=3, MAX_DETAIL_TURNS=8, one clarifying question
for a vague time, one alternative-slot offer for a full slot.

## Models (app/models.py, Pydantic v2)
```python
class TurnAnalysis(BaseModel):          # LLM structured output for ONE customer reply
    intent: Literal["answer","question","not_home","cancel","reschedule","do_not_call","unclear"]
    appliance_problem: str | None = None      # in English
    address_landmark: str | None = None
    preferred_slot: SlotCode | None = None    # only when the customer is definite
    slot_certainty: Literal["certain","vague","none"] = "none"
    suggested_slot: SlotCode | None = None    # best guess when vague
    preferred_day: Literal["tomorrow","another_day"] | None = None
    urgent: bool = False
    urgency_reason: str | None = None
    question: str | None = None
    language: Literal["en","hi","hinglish"] = "en"

class Turn(BaseModel):        speaker: Literal["agent","customer"]; text: str
class CallResult(BaseModel):  visit_id: str; outcome: CallOutcome; attempts: int
                              keys: list[str]; transcript: list[Turn]
class DetailResult(BaseModel):
    visit_id: str
    appliance_problem: str | None = None
    address_landmark: str | None = None
    preferred_slot: SlotCode | None = None
    slot_certainty: Literal["certain","vague","none"] = "none"
    suggested_slot: SlotCode | None = None
    preferred_day: Literal["tomorrow","another_day"] | None = None
    time_text: str | None = None            # customer's own words about time
    language: Literal["en","hi","hinglish"] = "en"
    urgent: bool = False
    urgency_reason: str | None = None
    not_home: bool = False
    cancelled: bool = False
    do_not_call: bool = False
    slot_unavailable: bool = False
    llm_failed: bool = False
    unanswered_questions: list[str] = []
    transcript: list[Turn] = []
class HumanTask(BaseModel):   visit_id: str; reason: TaskReason; priority: int; note: str
class CaseDecision(BaseModel):
    visit_id: str
    visit_status: VisitStatus
    booking_action: Literal["keep","confirm","move","release","create","none"]
    target_slot: SlotCode | None = None
    reason: str                               # one line, plain English
    tasks: list[HumanTask] = []
```

## Key signatures
```python
# channels/base.py
class CustomerChannel(Protocol):
    def dial(self, visit_id: str, attempt: int) -> bool: ...   # True if answered
    def say(self, text: str) -> None: ...
    def listen(self) -> str | None: ...                        # key or speech/text; None = silence

# services/safety.py
def screen(text: str) -> Literal["urgent","do_not_call"] | None
# services/booking.py
def free_slots(visit_date) -> dict[str, list[str]]     # slot -> free technician ids
def move(visit_id, slot) -> str                        # technician id; raises SlotFull
def confirm(visit_id) / release(visit_id) / create(visit_id, slot) -> str
# services/rag.py
def answer(question: str) -> RagAnswer                 # answerable: bool, text: str, sources: list[str]
# agents
def run_call(visit: dict, channel) -> CallResult
def run_detail(visit: dict, call: CallResult, channel) -> DetailResult
def next_waitlist(allowed: list[str] | None) -> str | None
def build_schedule(run_id: str) -> list[dict]
# services/triage.py
def decide(visit: dict, call: CallResult, detail: DetailResult | None) -> CaseDecision
```

## Fixed agent messages
| Key | Text |
|---|---|
| MENU | Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule. |
| CONFIRM | Thank you, your visit is noted. I need a few details. |
| CANCEL | Your visit for tomorrow is cancelled. Thank you for telling us. |
| RESCHEDULE | Sure, let us find a better time. I need a few details. |
| WRONG_KEY | Sorry, that is not a valid option. |
| GIVE_UP | I will ask our team member to call you. Thank you. |
| DNC | Understood. We will not call you again. Our team will check your booking. |
| URGENT | Please stop using the appliance and switch off its power if it is safe to do so. If you see smoke or fire, leave the area and call 112. Our team will call you right away. |
| NOT_HOME | No problem. Would you like to cancel, or choose another time? |
| Q_PROBLEM | What problem are you facing with the appliance? |
| Q_LANDMARK | Please tell me a landmark near your address. |
| Q_SLOT_CONFIRM | You are booked for {slot}. Does that time work, or do you prefer another? |
| Q_SLOT_NEW | What time tomorrow suits you? 9-11, 11-1, 2-4 or 4-6? |
| CLARIFY_SLOT | To be sure: 2 to 4, or 4 to 6? (adjust the options to the vague window) |
| SLOT_FULL | Sorry, {slot} is full. Free times are {free}. Would any of these work? |
| NO_ANSWER_KNOWN | I do not have that information. I have passed your question to our team. |
| CLOSE | Thank you. Goodbye. |

## Decision rules (triage.decide): first matching row wins
| # | Condition | Visit status | Booking | Human task (priority) |
|---|---|---|---|---|
| 1 | urgent | needs_human | keep | urgent_safety (1) |
| 2 | do_not_call | needs_human | keep | do_not_call (2) |
| 3 | cancelled (key 2 or spoken) | cancelled | release | none |
| 4 | not_home and no definite new slot tomorrow | reschedule_pending | release | not_home_reschedule (3) |
| 5 | no_answer after 2 attempts | unconfirmed | keep | no_answer (2) |
| 6 | invalid_input 3 times | needs_human | keep | wrong_key (3) |
| 7 | llm_failed | needs_human | keep | llm_failure (2) |
| 8 | preferred_day = another_day | reschedule_pending | release | not_home_reschedule (3) |
| 9 | slot_certainty vague, or reschedule with no slot | needs_human | keep | unclear_slot (3), note carries suggested_slot |
| 10 | slot_unavailable | needs_human | keep | slot_unavailable (3) |
| 11 | definite slot differs from booked slot | confirmed | move (SlotFull -> row 10) | none |
| 12 | otherwise | confirmed | confirm (create for waitlist) | none |

Extra rule: every unanswered question adds an unanswered_question task (3) without changing the status.
Waitlist visits (status waitlisted): no booking exists, so keep/release mean "none".
No answer or silence from a waitlist customer: stays waitlisted, no task. Unclear/urgent/DNC still create tasks.
