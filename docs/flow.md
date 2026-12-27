# Agent flow

```mermaid
flowchart TD
  A([Start]) --> P[pick_next]
  P -->|visit in queue| C[calling_agent]
  P -->|queue empty| D[decision_agent]
  C -->|confirm / reschedule| DT[detail_agent + RAG]
  C -->|cancel / no answer / wrong key / DNC / urgent| R[record_case]
  DT --> R
  R -->|urgent| U[urgent_handoff: interrupt]
  R -->|otherwise| P
  U --> P
  D -->|waitlist candidate for a free slot| P
  D -->|nothing left| H[human_review: interrupt]
  H --> E([End: final schedule])
```
